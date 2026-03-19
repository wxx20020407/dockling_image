"""
Docling 文档转换 HTTP 服务

POST /convert
  - multipart/form-data: file=@document.pdf
  - 返回: { "markdown": "...", "filename": "..." }

POST /convert-path
  - JSON: { "path": "/workspace/kb/xxx.pdf" }
  - 返回: { "markdown": "...", "filename": "..." }

GET /health
  - 返回: { "status": "ok" }
"""

import os
import tempfile
import traceback
from flask import Flask, request, jsonify

app = Flask(__name__)

# 延迟加载 converter（首次请求时初始化，避免启动慢）
_converter = None

def get_converter():
    global _converter
    if _converter is None:
        print('[docling] Loading models (first time, may take a minute)...')
        from docling.document_converter import DocumentConverter
        _converter = DocumentConverter()
        print('[docling] Models loaded.')
    return _converter


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})


@app.route('/convert', methods=['POST'])
def convert_upload():
    """通过上传文件转换"""
    if 'file' not in request.files:
        return jsonify({'error': '需要上传 file 字段'}), 400

    f = request.files['file']
    if not f.filename:
        return jsonify({'error': '文件名为空'}), 400

    # 保存到临时文件
    suffix = os.path.splitext(f.filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name

    try:
        converter = get_converter()
        result = converter.convert(tmp_path)
        md = result.document.export_to_markdown()
        return jsonify({'markdown': md, 'filename': f.filename})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
    finally:
        os.unlink(tmp_path)


@app.route('/convert-path', methods=['POST'])
def convert_path():
    """通过容器内文件路径转换（agent 用这个）"""
    data = request.get_json(force=True)
    filepath = data.get('path', '')

    if not filepath:
        return jsonify({'error': '需要 path 参数'}), 400

    if not os.path.exists(filepath):
        return jsonify({'error': f'文件不存在: {filepath}'}), 404

    try:
        converter = get_converter()
        result = converter.convert(filepath)
        md = result.document.export_to_markdown()
        return jsonify({'markdown': md, 'filename': os.path.basename(filepath)})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f'[docling] Server starting on :{port}')
    app.run(host='0.0.0.0', port=port)
