#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拼豆图纸生成器 Web 应用
依赖: pip install fastapi uvicorn pillow rembg tencentcloud-sdk-python
启动前设置环境变量:
  export TENCENT_SECRET_ID="你的SecretId"
  export TENCENT_SECRET_KEY="你的SecretKey"
运行: python app.py
"""

import os
import json
import base64
from io import BytesIO
from PIL import Image
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Response
from fastapi.responses import HTMLResponse
from tencentcloud.common import credential
from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
from tencentcloud.aiart.v20221229 import aiart_client, models

app = FastAPI()

def remove_background(image: Image.Image) -> Image.Image:
    try:
        from rembg import remove
        return remove(image)
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": f"抠图失败: {str(e)}"})

def cartoonize_image(image: Image.Image) -> Image.Image:
    try:
        secret_id = os.environ.get("TENCENT_SECRET_ID")
        secret_key = os.environ.get("TENCENT_SECRET_KEY")
        if not secret_id or not secret_key:
            raise HTTPException(status_code=500, detail={"error": "未配置腾讯云密钥"})
        
        cred = credential.Credential(secret_id, secret_key)
        client = aiart_client.AiartClient(cred, "ap-guangzhou")
        
        buffered = BytesIO()
        image.save(buffered, format="PNG")
        img_base64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
        
        req = models.ImageToonifyRequest()
        req.InputImage = img_base64
        
        resp = client.ImageToonify(req)
        result_base64 = resp.ResultImage
        
        img_bytes = base64.b64decode(result_base64)
        return Image.open(BytesIO(img_bytes))
    
    except TencentCloudSDKException as e:
        raise HTTPException(status_code=500, detail={"error": f"卡通化服务暂时不可用: {str(e)}"})
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": f"卡通化失败: {str(e)}"})

@app.post("/api/process")
async def process_image(
    image: UploadFile = File(...),
    remove_bg: bool = Form(True),
    cartoonize: bool = Form(True)
):
    try:
        img_bytes = await image.read()
        img = Image.open(BytesIO(img_bytes)).convert("RGBA")
        
        if remove_bg:
            img = remove_background(img)
        
        if cartoonize:
            img = cartoonize_image(img)
        
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        return Response(content=buffered.getvalue(), media_type="image/png")
    
    except HTTPException as e:
        return Response(content=json.dumps(e.detail), media_type="application/json", status_code=e.status_code)
    except Exception as e:
        return Response(content=json.dumps({"error": "处理失败: " + str(e)}), media_type="application/json", status_code=500)

@app.get("/", response_class=HTMLResponse)
async def get_index():
    return HTMLResponse(content=FRONTEND_HTML)

FRONTEND_HTML = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>拼豆图纸生成器</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; padding: 20px; }
        .container { max-width: 900px; margin: 0 auto; }
        .card { background: white; border-radius: 16px; padding: 24px; margin-bottom: 20px; box-shadow: 0 10px 40px rgba(0,0,0,0.15); }
        .card h2 { color: #333; margin-bottom: 20px; font-size: 1.25rem; }
        
        .upload-area { border: 2px dashed #ddd; border-radius: 12px; padding: 40px 20px; text-align: center; cursor: pointer; transition: all 0.3s; }
        .upload-area:hover, .upload-area.dragover { border-color: #667eea; background: #f8f9ff; }
        .upload-area input { display: none; }
        .upload-area .icon { font-size: 48px; margin-bottom: 12px; }
        .upload-area .text { color: #666; font-size: 1rem; }
        
        .preview-img { max-width: 200px; max-height: 200px; margin-top: 16px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        
        .toggle-group { display: flex; gap: 24px; flex-wrap: wrap; }
        .toggle-item { display: flex; align-items: center; gap: 8px; cursor: pointer; }
        .toggle-item input[type="checkbox"] { width: 20px; height: 20px; cursor: pointer; }
        .toggle-item label { color: #333; font-size: 1rem; }
        
        .size-section { margin-top: 16px; }
        .preset-select { width: 100%; padding: 10px 14px; border: 2px solid #e0e0e0; border-radius: 8px; font-size: 1rem; background: white; cursor: pointer; }
        .preset-desc { color: #666; font-size: 0.875rem; margin-top: 8px; }
        
        .custom-size { margin-top: 16px; padding: 16px; background: #f8f9fa; border-radius: 8px; }
        .custom-size.hidden { display: none; }
        .custom-size label { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
        .custom-size .inputs { display: flex; gap: 12px; }
        .custom-size input[type="number"] { width: 100px; padding: 8px 12px; border: 2px solid #e0e0e0; border-radius: 6px; font-size: 1rem; }
        .custom-size .cm-display { color: #666; font-size: 0.875rem; margin-top: 8px; }
        
        .btn { display: inline-flex; align-items: center; justify-content: center; padding: 12px 32px; border: none; border-radius: 8px; font-size: 1rem; font-weight: 600; cursor: pointer; transition: all 0.3s; }
        .btn-primary { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; }
        .btn-primary:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(102,126,234,0.4); }
        .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
        .btn-secondary { background: #f0f0f0; color: #333; }
        .btn-secondary:hover { background: #e0e0e0; }
        
        .canvas-container { overflow: auto; border: 2px solid #e0e0e0; border-radius: 8px; margin-top: 16px; background: #1a1a1a; }
        canvas { display: block; }
        
        .legend { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 16px; padding: 16px; background: #f8f9fa; border-radius: 8px; max-height: 200px; overflow-y: auto; }
        .legend-item { display: flex; align-items: center; gap: 6px; padding: 4px 8px; background: white; border-radius: 4px; }
        .legend-color { width: 20px; height: 20px; border-radius: 4px; }
        .legend-text { font-size: 0.8rem; color: #333; }
        
        .loading-spinner { display: inline-block; width: 20px; height: 20px; border: 2px solid #fff; border-top-color: transparent; border-radius: 50%; animation: spin 0.8s linear infinite; }
        @keyframes spin { to { transform: rotate(360deg); } }
        
        .actions { display: flex; gap: 12px; margin-top: 16px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="card">
            <h2>📷 上传图片</h2>
            <div class="upload-area" id="uploadArea">
                <div class="icon">📁</div>
                <div class="text">点击或拖拽上传图片</div>
                <input type="file" id="fileInput" accept="image/*">
                <img id="previewImg" class="preview-img" style="display: none;">
            </div>
        </div>
        
        <div class="card">
            <h2>⚙️ 处理选项</h2>
            <div class="toggle-group">
                <label class="toggle-item">
                    <input type="checkbox" id="removeBg" checked>
                    <span>抠图（移除背景）</span>
                </label>
                <label class="toggle-item">
                    <input type="checkbox" id="cartoonize" checked>
                    <span>卡通化（动漫风格）</span>
                </label>
            </div>
        </div>
        
        <div class="card">
            <h2>📐 图纸尺寸</h2>
            <select id="presetSelect" class="preset-select">
                <option value="standard">standard (52×52)</option>
                <option value="medium">medium (78×78)</option>
                <option value="large">large (104×104)</option>
                <option value="long">long (52×104)</option>
                <option value="mini15">mini15 (15×15)</option>
                <option value="mini20">mini20 (20×20)</option>
                <option value="mini30">mini30 (30×30)</option>
                <option value="custom">自定义尺寸</option>
            </select>
            <div id="presetDesc" class="preset-desc"></div>
            
            <div id="customSize" class="custom-size hidden">
                <label>
                    <input type="checkbox" id="customEnabled"> 启用自定义尺寸
                </label>
                <div class="inputs">
                    <input type="number" id="customWidth" min="5" max="200" value="52" placeholder="宽度">
                    <span>×</span>
                    <input type="number" id="customHeight" min="5" max="200" value="52" placeholder="高度">
                </div>
                <div id="cmDisplay" class="cm-display">一格0.26cm，当前约 13.52cm × 13.52cm</div>
            </div>
        </div>
        
        <div class="card">
            <button id="generateBtn" class="btn btn-primary" disabled>
                <span id="btnText">生成图纸</span>
                <span id="loading" class="loading-spinner" style="display: none;"></span>
            </button>
        </div>
        
        <div class="card">
            <h2>🎨 图纸预览</h2>
            <div class="canvas-container">
                <canvas id="mainCanvas"></canvas>
            </div>
            <div id="legend" class="legend" style="display: none;"></div>
            <div class="actions">
                <button id="downloadBtn" class="btn btn-secondary" disabled>下载 PNG</button>
            </div>
        </div>
    </div>

    <script>
        const PALETTE = [
            {"id":"A1","name":"A-1","hex":"#FAF4C8","rgb":[250,244,200]},{"id":"A2","name":"A-2","hex":"#FFFFD5","rgb":[255,255,213]},{"id":"A3","name":"A-3","hex":"#FEFF8B","rgb":[254,255,139]},{"id":"A4","name":"A-4","hex":"#FBED56","rgb":[251,237,86]},{"id":"A5","name":"A-5","hex":"#F4D738","rgb":[244,215,56]},
            {"id":"A6","name":"A-6","hex":"#FEAC4C","rgb":[254,172,76]},{"id":"A7","name":"A-7","hex":"#FE8B4C","rgb":[254,139,76]},{"id":"A8","name":"A-8","hex":"#FFDA45","rgb":[255,218,69]},{"id":"A9","name":"A-9","hex":"#FF995B","rgb":[255,153,91]},{"id":"A10","name":"A-10","hex":"#F77C31","rgb":[247,124,49]},
            {"id":"A11","name":"A-11","hex":"#FFDD99","rgb":[255,221,153]},{"id":"A12","name":"A-12","hex":"#FE9F72","rgb":[254,159,114]},{"id":"A13","name":"A-13","hex":"#FFC365","rgb":[255,195,101]},{"id":"A14","name":"A-14","hex":"#FD543D","rgb":[253,84,61]},{"id":"A15","name":"A-15","hex":"#FFF365","rgb":[255,243,101]},
            {"id":"A16","name":"A-16","hex":"#FFFF9F","rgb":[255,255,159]},{"id":"A17","name":"A-17","hex":"#FFE36E","rgb":[255,227,110]},{"id":"A18","name":"A-18","hex":"#FEBE7D","rgb":[254,190,125]},{"id":"A19","name":"A-19","hex":"#FD7C72","rgb":[253,124,114]},{"id":"A20","name":"A-20","hex":"#FFD568","rgb":[255,213,104]},
            {"id":"A21","name":"A-21","hex":"#FFE395","rgb":[255,227,149]},{"id":"A22","name":"A-22","hex":"#F4F57D","rgb":[244,245,125]},{"id":"A23","name":"A-23","hex":"#E6C9B7","rgb":[230,201,183]},{"id":"A24","name":"A-24","hex":"#F7F8A2","rgb":[247,248,162]},{"id":"A25","name":"A-25","hex":"#FFD67D","rgb":[255,214,125]},
            {"id":"A26","name":"A-26","hex":"#FFC830","rgb":[255,200,48]},{"id":"B1","name":"B-1","hex":"#E6EE31","rgb":[230,238,49]},{"id":"B2","name":"B-2","hex":"#63F347","rgb":[99,243,71]},{"id":"B3","name":"B-3","hex":"#9EF780","rgb":[158,247,128]},{"id":"B4","name":"B-4","hex":"#5DE035","rgb":[93,224,53]},
            {"id":"B5","name":"B-5","hex":"#35E352","rgb":[53,227,82]},{"id":"B6","name":"B-6","hex":"#65E2A6","rgb":[101,226,166]},{"id":"B7","name":"B-7","hex":"#3DAF80","rgb":[61,175,128]},{"id":"B8","name":"B-8","hex":"#1C9C4F","rgb":[28,156,79]},{"id":"B9","name":"B-9","hex":"#27523A","rgb":[39,82,58]},
            {"id":"B10","name":"B-10","hex":"#95D3C2","rgb":[149,211,194]},{"id":"B11","name":"B-11","hex":"#5D722A","rgb":[93,114,42]},{"id":"B12","name":"B-12","hex":"#166F41","rgb":[22,111,65]},{"id":"B13","name":"B-13","hex":"#CAEB7B","rgb":[202,235,123]},{"id":"B14","name":"B-14","hex":"#ADE946","rgb":[173,233,70]},
            {"id":"B15","name":"B-15","hex":"#2E5132","rgb":[46,81,50]},{"id":"B16","name":"B-16","hex":"#C5ED9C","rgb":[197,237,156]},{"id":"B17","name":"B-17","hex":"#9BB13A","rgb":[155,177,58]},{"id":"B18","name":"B-18","hex":"#E6EE49","rgb":[230,238,73]},{"id":"B19","name":"B-19","hex":"#24B88C","rgb":[36,184,140]},
            {"id":"B20","name":"B-20","hex":"#C2F0CC","rgb":[194,240,204]},{"id":"B21","name":"B-21","hex":"#156A6B","rgb":[21,106,107]},{"id":"B22","name":"B-22","hex":"#0B3C43","rgb":[11,60,67]},{"id":"B23","name":"B-23","hex":"#303A21","rgb":[48,58,33]},{"id":"B24","name":"B-24","hex":"#EEFCA5","rgb":[238,252,165]},
            {"id":"B25","name":"B-25","hex":"#4E846D","rgb":[78,132,109]},{"id":"B26","name":"B-26","hex":"#8D7A35","rgb":[141,122,53]},{"id":"B27","name":"B-27","hex":"#CCE1AF","rgb":[204,225,175]},{"id":"B28","name":"B-28","hex":"#9EE5B9","rgb":[158,229,185]},{"id":"B29","name":"B-29","hex":"#C5E254","rgb":[197,226,84]},
            {"id":"B30","name":"B-30","hex":"#E2FCB1","rgb":[226,252,177]},{"id":"B31","name":"B-31","hex":"#B0E792","rgb":[176,231,146]},{"id":"B32","name":"B-32","hex":"#9CAB5A","rgb":[156,171,90]},{"id":"C1","name":"C-1","hex":"#E8FFE7","rgb":[232,255,231]},{"id":"C2","name":"C-2","hex":"#A9F9FC","rgb":[169,249,252]},
            {"id":"C3","name":"C-3","hex":"#A0E2FB","rgb":[160,226,251]},{"id":"C4","name":"C-4","hex":"#41CCFF","rgb":[65,204,255]},{"id":"C5","name":"C-5","hex":"#01ACEB","rgb":[1,172,235]},{"id":"C6","name":"C-6","hex":"#50AAF0","rgb":[80,170,240]},{"id":"C7","name":"C-7","hex":"#3677D2","rgb":[54,119,210]},
            {"id":"C8","name":"C-8","hex":"#0F54C0","rgb":[15,84,192]},{"id":"C9","name":"C-9","hex":"#324BCA","rgb":[50,75,202]},{"id":"C10","name":"C-10","hex":"#3EBCE2","rgb":[62,188,226]},{"id":"C11","name":"C-11","hex":"#28DDDE","rgb":[40,221,222]},{"id":"C12","name":"C-12","hex":"#1C334D","rgb":[28,51,77]},
            {"id":"C13","name":"C-13","hex":"#CDE8FF","rgb":[205,232,255]},{"id":"C14","name":"C-14","hex":"#D5FDFF","rgb":[213,253,255]},{"id":"C15","name":"C-15","hex":"#22C4C6","rgb":[34,196,198]},{"id":"C16","name":"C-16","hex":"#1557A8","rgb":[21,87,168]},{"id":"C17","name":"C-17","hex":"#04D1F6","rgb":[4,209,246]},
            {"id":"C18","name":"C-18","hex":"#1D3344","rgb":[29,51,68]},{"id":"C19","name":"C-19","hex":"#1887A2","rgb":[24,135,162]},{"id":"C20","name":"C-20","hex":"#176DAF","rgb":[23,109,175]},{"id":"C21","name":"C-21","hex":"#BEDDFF","rgb":[190,221,255]},{"id":"C22","name":"C-22","hex":"#67B4BE","rgb":[103,180,190]},
            {"id":"C23","name":"C-23","hex":"#C8E2FF","rgb":[200,226,255]},{"id":"C24","name":"C-24","hex":"#7CC4FF","rgb":[124,196,255]},{"id":"C25","name":"C-25","hex":"#A9E5E5","rgb":[169,229,229]},{"id":"C26","name":"C-26","hex":"#3CAED8","rgb":[60,174,216]},{"id":"C27","name":"C-27","hex":"#D3DFFA","rgb":[211,223,250]},
            {"id":"C28","name":"C-28","hex":"#BBCFED","rgb":[187,207,237]},{"id":"C29","name":"C-29","hex":"#34488E","rgb":[52,72,142]},{"id":"D1","name":"D-1","hex":"#AEB4F2","rgb":[174,180,242]},{"id":"D2","name":"D-2","hex":"#858EDD","rgb":[133,142,221]},{"id":"D3","name":"D-3","hex":"#2F54AF","rgb":[47,84,175]},
            {"id":"D4","name":"D-4","hex":"#182A84","rgb":[24,42,132]},{"id":"D5","name":"D-5","hex":"#B843C5","rgb":[184,67,197]},{"id":"D6","name":"D-6","hex":"#AC7BDE","rgb":[172,123,222]},{"id":"D7","name":"D-7","hex":"#8854B3","rgb":[136,84,179]},{"id":"D8","name":"D-8","hex":"#E2D3FF","rgb":[226,211,255]},
            {"id":"D9","name":"D-9","hex":"#D5B9F8","rgb":[213,185,248]},{"id":"D10","name":"D-10","hex":"#361851","rgb":[54,24,81]},{"id":"D11","name":"D-11","hex":"#B9BAE1","rgb":[185,186,225]},{"id":"D12","name":"D-12","hex":"#DE9AD4","rgb":[222,154,212]},{"id":"D13","name":"D-13","hex":"#B90095","rgb":[185,0,149]},
            {"id":"D14","name":"D-14","hex":"#8B279B","rgb":[139,39,155]},{"id":"D15","name":"D-15","hex":"#2F1F90","rgb":[47,31,144]},{"id":"D16","name":"D-16","hex":"#E3E1EE","rgb":[227,225,238]},{"id":"D17","name":"D-17","hex":"#C4D4F6","rgb":[196,212,246]},{"id":"D18","name":"D-18","hex":"#A45EC7","rgb":[164,94,199]},
            {"id":"D19","name":"D-19","hex":"#D8C3D7","rgb":[216,195,215]},{"id":"D20","name":"D-20","hex":"#9C32B2","rgb":[156,50,178]},{"id":"D21","name":"D-21","hex":"#9A009B","rgb":[154,0,155]},{"id":"D22","name":"D-22","hex":"#333A95","rgb":[51,58,149]},{"id":"D23","name":"D-23","hex":"#EBDAFC","rgb":[235,218,252]},
            {"id":"D24","name":"D-24","hex":"#778600","rgb":[119,134,0]},{"id":"D25","name":"D-25","hex":"#494FC7","rgb":[73,79,199]},{"id":"D26","name":"D-26","hex":"#DFC2F8","rgb":[223,194,248]},{"id":"E1","name":"E-1","hex":"#FDD3CC","rgb":[253,211,204]},{"id":"E2","name":"E-2","hex":"#FEC0DF","rgb":[254,192,223]},
            {"id":"E3","name":"E-3","hex":"#FFB7E7","rgb":[255,183,231]},{"id":"E4","name":"E-4","hex":"#E8649E","rgb":[232,100,158]},{"id":"E5","name":"E-5","hex":"#F551A2","rgb":[245,81,162]},{"id":"E6","name":"E-6","hex":"#F13D74","rgb":[241,61,116]},{"id":"E7","name":"E-7","hex":"#C63478","rgb":[198,52,120]},
            {"id":"E8","name":"E-8","hex":"#FFDBE9","rgb":[255,219,233]},{"id":"E9","name":"E-9","hex":"#E970CC","rgb":[233,112,204]},{"id":"E10","name":"E-10","hex":"#D33793","rgb":[211,55,147]},{"id":"E11","name":"E-11","hex":"#FCDDD2","rgb":[252,221,210]},{"id":"E12","name":"E-12","hex":"#F78FC3","rgb":[247,143,195]},
            {"id":"E13","name":"E-13","hex":"#B5006D","rgb":[181,0,109]},{"id":"E14","name":"E-14","hex":"#FFD1BA","rgb":[255,209,186]},{"id":"E15","name":"E-15","hex":"#F8C7C9","rgb":[248,199,201]},{"id":"E16","name":"E-16","hex":"#FFF3EB","rgb":[255,243,235]},{"id":"E17","name":"E-17","hex":"#FFE2EA","rgb":[255,226,234]},
            {"id":"E18","name":"E-18","hex":"#FFC7DB","rgb":[255,199,219]},{"id":"E19","name":"E-19","hex":"#FEBAD5","rgb":[254,186,213]},{"id":"E20","name":"E-20","hex":"#D8C7D1","rgb":[216,199,209]},{"id":"E21","name":"E-21","hex":"#BD9DA1","rgb":[189,157,161]},{"id":"E22","name":"E-22","hex":"#B785A1","rgb":[183,133,161]},
            {"id":"E23","name":"E-23","hex":"#937A8D","rgb":[147,122,141]},{"id":"E24","name":"E-24","hex":"#E1BCE8","rgb":[225,188,232]},{"id":"F1","name":"F-1","hex":"#FD957B","rgb":[253,149,123]},{"id":"F2","name":"F-2","hex":"#FC3D46","rgb":[252,61,70]},{"id":"F3","name":"F-3","hex":"#F74941","rgb":[247,73,65]},
            {"id":"F4","name":"F-4","hex":"#FC283C","rgb":[252,40,60]},{"id":"F5","name":"F-5","hex":"#E7002F","rgb":[231,0,47]},{"id":"F6","name":"F-6","hex":"#943630","rgb":[148,54,48]},{"id":"F7","name":"F-7","hex":"#971937","rgb":[151,25,55]},{"id":"F8","name":"F-8","hex":"#BC0028","rgb":[188,0,40]},
            {"id":"F9","name":"F-9","hex":"#E2677A","rgb":[226,103,122]},{"id":"F10","name":"F-10","hex":"#8A4526","rgb":[138,69,38]},{"id":"F11","name":"F-11","hex":"#5A2121","rgb":[90,33,33]},{"id":"F12","name":"F-12","hex":"#FD4E6A","rgb":[253,78,106]},{"id":"F13","name":"F-13","hex":"#F35744","rgb":[243,87,68]},
            {"id":"F14","name":"F-14","hex":"#FFA9AD","rgb":[255,169,173]},{"id":"F15","name":"F-15","hex":"#D30022","rgb":[211,0,34]},{"id":"F16","name":"F-16","hex":"#FEC2A6","rgb":[254,194,166]},{"id":"F17","name":"F-17","hex":"#E69C79","rgb":[230,156,121]},{"id":"F18","name":"F-18","hex":"#D37C46","rgb":[211,124,70]},
            {"id":"F19","name":"F-19","hex":"#C1444A","rgb":[193,68,74]},{"id":"F20","name":"F-20","hex":"#CD9391","rgb":[205,147,145]},{"id":"F21","name":"F-21","hex":"#F7B4C6","rgb":[247,180,198]},{"id":"F22","name":"F-22","hex":"#FDC0D0","rgb":[253,192,208]},{"id":"F23","name":"F-23","hex":"#F67E66","rgb":[246,126,102]},
            {"id":"F24","name":"F-24","hex":"#E698AA","rgb":[230,152,170]},{"id":"F25","name":"F-25","hex":"#E54B4F","rgb":[229,75,79]},{"id":"G1","name":"G-1","hex":"#FFE2CE","rgb":[255,226,206]},{"id":"G2","name":"G-2","hex":"#FFC4AA","rgb":[255,196,170]},{"id":"G3","name":"G-3","hex":"#F4C3A5","rgb":[244,195,165]},
            {"id":"G4","name":"G-4","hex":"#E1B383","rgb":[225,179,131]},{"id":"G5","name":"G-5","hex":"#EDB045","rgb":[237,176,69]},{"id":"G6","name":"G-6","hex":"#E99C17","rgb":[233,156,23]},{"id":"G7","name":"G-7","hex":"#9D5B3E","rgb":[157,91,62]},{"id":"G8","name":"G-8","hex":"#753832","rgb":[117,56,50]},
            {"id":"G9","name":"G-9","hex":"#E6B483","rgb":[230,180,131]},{"id":"G10","name":"G-10","hex":"#D98C39","rgb":[217,140,57]},{"id":"G11","name":"G-11","hex":"#E0C593","rgb":[224,197,147]},{"id":"G12","name":"G-12","hex":"#FFC890","rgb":[255,200,144]},{"id":"G13","name":"G-13","hex":"#B7714A","rgb":[183,113,74]},
            {"id":"G14","name":"G-14","hex":"#8D614C","rgb":[141,97,76]},{"id":"G15","name":"G-15","hex":"#FCF9E0","rgb":[252,249,224]},{"id":"G16","name":"G-16","hex":"#F2D9BA","rgb":[242,217,186]},{"id":"G17","name":"G-17","hex":"#78524B","rgb":[120,82,75]},{"id":"G18","name":"G-18","hex":"#FFE4CC","rgb":[255,228,204]},
            {"id":"G19","name":"G-19","hex":"#E07935","rgb":[224,121,53]},{"id":"G20","name":"G-20","hex":"#A94023","rgb":[169,64,35]},{"id":"G21","name":"G-21","hex":"#B88558","rgb":[184,133,88]},{"id":"H1","name":"H-1","hex":"#FDFBFF","rgb":[253,251,255]},{"id":"H2","name":"H-2","hex":"#FEFFFF","rgb":[254,255,255]},
            {"id":"H3","name":"H-3","hex":"#B6B1BA","rgb":[182,177,186]},{"id":"H4","name":"H-4","hex":"#89858C","rgb":[137,133,140]},{"id":"H5","name":"H-5","hex":"#48464E","rgb":[72,70,78]},{"id":"H6","name":"H-6","hex":"#2F2B2F","rgb":[47,43,47]},{"id":"H7","name":"H-7","hex":"#000000","rgb":[0,0,0]},
            {"id":"H8","name":"H-8","hex":"#E7D6DB","rgb":[231,214,219]},{"id":"H9","name":"H-9","hex":"#EDEDED","rgb":[237,237,237]},{"id":"H10","name":"H-10","hex":"#EEE9EA","rgb":[238,233,234]},{"id":"H11","name":"H-11","hex":"#CECDD5","rgb":[206,205,213]},{"id":"H12","name":"H-12","hex":"#FFF5ED","rgb":[255,245,237]},
            {"id":"H13","name":"H-13","hex":"#F5ECD2","rgb":[245,236,210]},{"id":"H14","name":"H-14","hex":"#CFD7D3","rgb":[207,215,211]},{"id":"H15","name":"H-15","hex":"#98A6A8","rgb":[152,166,168]},{"id":"H16","name":"H-16","hex":"#1D1414","rgb":[29,20,20]},{"id":"H17","name":"H-17","hex":"#F1EDED","rgb":[241,237,237]},
            {"id":"H18","name":"H-18","hex":"#FFFDF0","rgb":[255,253,240]},{"id":"H19","name":"H-19","hex":"#F6EFE2","rgb":[246,239,226]},{"id":"H20","name":"H-20","hex":"#949FA3","rgb":[148,159,163]},{"id":"H21","name":"H-21","hex":"#FFFBE1","rgb":[255,251,225]},{"id":"H22","name":"H-22","hex":"#CACAD4","rgb":[202,202,212]},
            {"id":"H23","name":"H-23","hex":"#9A9D94","rgb":[154,157,148]},{"id":"M1","name":"M-1","hex":"#BCC6B8","rgb":[188,198,184]},{"id":"M2","name":"M-2","hex":"#8AA386","rgb":[138,163,134]},{"id":"M3","name":"M-3","hex":"#697D80","rgb":[105,125,128]},{"id":"M4","name":"M-4","hex":"#E3D2BC","rgb":[227,210,188]},
            {"id":"M5","name":"M-5","hex":"#D0CCAA","rgb":[208,204,170]},{"id":"M6","name":"M-6","hex":"#B0A782","rgb":[176,167,130]},{"id":"M7","name":"M-7","hex":"#B4A497","rgb":[180,164,151]},{"id":"M8","name":"M-8","hex":"#B38281","rgb":[179,130,129]},{"id":"M9","name":"M-9","hex":"#A58767","rgb":[165,135,103]},
            {"id":"M10","name":"M-10","hex":"#C5B2BC","rgb":[197,178,188]},{"id":"M11","name":"M-11","hex":"#9F7594","rgb":[159,117,148]},{"id":"M12","name":"M-12","hex":"#644749","rgb":[100,71,73]},{"id":"M13","name":"M-13","hex":"#D19066","rgb":[209,144,102]},{"id":"M14","name":"M-14","hex":"#C77362","rgb":[199,115,98]},
            {"id":"M15","name":"M-15","hex":"#757D78","rgb":[117,125,120]},{"id":"P1","name":"P-1","hex":"#FCF7F8","rgb":[252,247,248]},{"id":"P2","name":"P-2","hex":"#B0A9AC","rgb":[176,169,172]},{"id":"P3","name":"P-3","hex":"#AFDCAB","rgb":[175,220,171]},{"id":"P4","name":"P-4","hex":"#FEA49F","rgb":[254,164,159]},
            {"id":"P5","name":"P-5","hex":"#EE8C3E","rgb":[238,140,62]},{"id":"P6","name":"P-6","hex":"#5FD0A7","rgb":[95,208,167]},{"id":"P7","name":"P-7","hex":"#EB9270","rgb":[235,146,112]},{"id":"P8","name":"P-8","hex":"#F0D958","rgb":[240,217,88]},{"id":"P9","name":"P-9","hex":"#D9D9D9","rgb":[217,217,217]},
            {"id":"P10","name":"P-10","hex":"#D9C7EA","rgb":[217,199,234]},{"id":"P11","name":"P-11","hex":"#F3ECC9","rgb":[243,236,201]},{"id":"P12","name":"P-12","hex":"#E6EEF2","rgb":[230,238,242]},{"id":"P13","name":"P-13","hex":"#AACBEF","rgb":[170,203,239]},{"id":"P14","name":"P-14","hex":"#337680","rgb":[51,118,128]},
            {"id":"P15","name":"P-15","hex":"#668575","rgb":[102,133,117]},{"id":"P16","name":"P-16","hex":"#FEBF45","rgb":[254,191,69]},{"id":"P17","name":"P-17","hex":"#FEA324","rgb":[254,163,36]},{"id":"P18","name":"P-18","hex":"#FEB89F","rgb":[254,184,159]},{"id":"P19","name":"P-19","hex":"#FFFEEC","rgb":[255,254,236]},
            {"id":"P20","name":"P-20","hex":"#FEBECF","rgb":[254,190,207]},{"id":"P21","name":"P-21","hex":"#ECBEBF","rgb":[236,190,191]},{"id":"P22","name":"P-22","hex":"#E4A89F","rgb":[228,168,159]},{"id":"P23","name":"P-23","hex":"#A56268","rgb":[165,98,104]},{"id":"Q1","name":"Q-1","hex":"#F2A5E8","rgb":[242,165,232]},
            {"id":"Q2","name":"Q-2","hex":"#E9EC91","rgb":[233,236,145]},{"id":"Q3","name":"Q-3","hex":"#FFFF00","rgb":[255,255,0]},{"id":"Q4","name":"Q-4","hex":"#FFEBFA","rgb":[255,235,250]},{"id":"Q5","name":"Q-5","hex":"#76CEDE","rgb":[118,206,222]},{"id":"R1","name":"R-1","hex":"#D50D21","rgb":[213,13,33]},
            {"id":"R2","name":"R-2","hex":"#F92F83","rgb":[249,47,131]},{"id":"R3","name":"R-3","hex":"#FD8324","rgb":[253,131,36]},{"id":"R4","name":"R-4","hex":"#F8EC31","rgb":[248,236,49]},{"id":"R5","name":"R-5","hex":"#35C75B","rgb":[53,199,91]},{"id":"R6","name":"R-6","hex":"#238891","rgb":[35,136,145]},
            {"id":"R7","name":"R-7","hex":"#19779D","rgb":[25,119,157]},{"id":"R8","name":"R-8","hex":"#1A60C3","rgb":[26,96,195]},{"id":"R9","name":"R-9","hex":"#9A56B4","rgb":[154,86,180]},{"id":"R10","name":"R-10","hex":"#FFDB4C","rgb":[255,219,76]},{"id":"R11","name":"R-11","hex":"#FFEBFA","rgb":[255,235,250]},
            {"id":"R12","name":"R-12","hex":"#D8D5CE","rgb":[216,213,206]},{"id":"R13","name":"R-13","hex":"#55514C","rgb":[85,81,76]},{"id":"R14","name":"R-14","hex":"#9FE4DF","rgb":[159,228,223]},{"id":"R15","name":"R-15","hex":"#77CEE9","rgb":[119,206,233]},{"id":"R16","name":"R-16","hex":"#3ECFCA","rgb":[62,207,202]},
            {"id":"R17","name":"R-17","hex":"#4A867A","rgb":[74,134,122]},{"id":"R18","name":"R-18","hex":"#7FCD9D","rgb":[127,205,157]},{"id":"R19","name":"R-19","hex":"#CDE55D","rgb":[205,229,93]},{"id":"R20","name":"R-20","hex":"#E8C7B4","rgb":[232,199,180]},{"id":"R21","name":"R-21","hex":"#AD6F3C","rgb":[173,111,60]},
            {"id":"R22","name":"R-22","hex":"#6C372F","rgb":[108,55,47]},{"id":"R23","name":"R-23","hex":"#FEB872","rgb":[254,184,114]},{"id":"R24","name":"R-24","hex":"#F3C1C0","rgb":[243,193,192]},{"id":"R25","name":"R-25","hex":"#C9675E","rgb":[201,103,94]},{"id":"R26","name":"R-26","hex":"#D293BE","rgb":[210,147,190]},
            {"id":"R27","name":"R-27","hex":"#EA8CB1","rgb":[234,140,177]},{"id":"R28","name":"R-28","hex":"#9C87D6","rgb":[156,135,214]},{"id":"T1","name":"T-1","hex":"#FFFFFF","rgb":[255,255,255]},{"id":"Y1","name":"Y-1","hex":"#FD6FB4","rgb":[253,111,180]},{"id":"Y2","name":"Y-2","hex":"#FEB481","rgb":[254,180,129]},
            {"id":"Y3","name":"Y-3","hex":"#D7FAA0","rgb":[215,250,160]},{"id":"Y4","name":"Y-4","hex":"#8BDBFA","rgb":[139,219,250]},{"id":"Y5","name":"Y-5","hex":"#E987EA","rgb":[233,135,234]},{"id":"ZG1","name":"ZG-1","hex":"#DAABB3","rgb":[218,171,179]},{"id":"ZG2","name":"ZG-2","hex":"#D6AA87","rgb":[214,170,135]},
            {"id":"ZG3","name":"ZG-3","hex":"#C1BD8D","rgb":[193,189,141]},{"id":"ZG4","name":"ZG-4","hex":"#96869F","rgb":[150,134,159]},{"id":"ZG5","name":"ZG-5","hex":"#8490A6","rgb":[132,144,166]},{"id":"ZG6","name":"ZG-6","hex":"#94BFE2","rgb":[148,191,226]},{"id":"ZG7","name":"ZG-7","hex":"#E2A9D2","rgb":[226,169,210]},
            {"id":"ZG8","name":"ZG-8","hex":"#AB91C0","rgb":[171,145,192]}
        ];

        const PRESETS = {
            "standard": { w: 52, h: 52, desc: "标准尺寸，适合大多数图案" },
            "medium": { w: 78, h: 78, desc: "中等尺寸，适合较复杂图案" },
            "large": { w: 104, h: 104, desc: "大尺寸，适合精细图案" },
            "long": { w: 52, h: 104, desc: "长条形，适合横幅图案" },
            "mini15": { w: 15, h: 15, desc: "迷你尺寸，适合简单小图案" },
            "mini20": { w: 20, h: 20, desc: "小尺寸，适合简单图案" },
            "mini30": { w: 30, h: 30, desc: "中小型，适合中等复杂度" },
            "custom": { w: 52, h: 52, desc: "自定义尺寸" }
        };

        let selectedFile = null;
        let processedImage = null;
        const cellSize = 20;
        const scale = 0.26;

        function hexToRgb(hex) {
            const result = /^#?([a-f0-9]{2})([a-f0-9]{2})([a-f0-9]{2})$/i.exec(hex);
            return result ? [
                parseInt(result[1], 16),
                parseInt(result[2], 16),
                parseInt(result[3], 16)
            ] : null;
        }

        function rgbToHex(r, g, b) {
            return "#" + [r, g, b].map(x => {
                const hex = x.toString(16);
                return hex.length === 1 ? "0" + hex : hex;
            }).join("");
        }

        function distance(rgb1, rgb2) {
            const r = rgb1[0] - rgb2[0];
            const g = rgb1[1] - rgb2[1];
            const b = rgb1[2] - rgb2[2];
            return Math.sqrt(r * r + g * g + b * b);
        }

        function findClosestColor(rgb) {
            let minDist = Infinity;
            let closest = PALETTE[0];
            for (const color of PALETTE) {
                const dist = distance(rgb, color.rgb);
                if (dist < minDist) {
                    minDist = dist;
                    closest = color;
                }
            }
            return closest;
        }

        function getContrastColor(hex) {
            const rgb = hexToRgb(hex);
            if (!rgb) return "#000000";
            const luminance = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255;
            return luminance > 0.5 ? "#333333" : "#FFFFFF";
        }

        function updateCmDisplay() {
            const { w, h } = getCurrentSize();
            const cmW = (w * scale).toFixed(2);
            const cmH = (h * scale).toFixed(2);
            document.getElementById("cmDisplay").textContent = 
                `一格0.26cm，当前约 ${cmW}cm × ${cmH}cm`;
        }

        function getCurrentSize() {
            const preset = document.getElementById("presetSelect").value;
            if (preset === "custom" && document.getElementById("customEnabled").checked) {
                return {
                    w: parseInt(document.getElementById("customWidth").value) || 52,
                    h: parseInt(document.getElementById("customHeight").value) || 52
                };
            }
            return PRESETS[preset];
        }

        async function loadImage(url) {
            return new Promise((resolve, reject) => {
                const img = new Image();
                img.crossOrigin = "anonymous";
                img.onload = () => resolve(img);
                img.onerror = reject;
                img.src = url;
            });
        }

        async function generatePattern() {
            if (!processedImage || !selectedFile) return;

            const { w, h } = getCurrentSize();
            const img = await loadImage(processedImage);
            
            const tw = w;
            const th = h;
            
            let scaleW = tw / img.width;
            let scaleH = th / img.height;
            const minScale = Math.min(scaleW, scaleH);
            
            const scaledW = Math.floor(img.width * minScale);
            const scaledH = Math.floor(img.height * minScale);
            
            const offsetX = Math.floor((tw - scaledW) / 2);
            const offsetY = Math.floor((th - scaledH) / 2);

            const tempCanvas = document.createElement("canvas");
            tempCanvas.width = scaledW;
            tempCanvas.height = scaledH;
            const tempCtx = tempCanvas.getContext("2d");
            tempCtx.drawImage(img, 0, 0, scaledW, scaledH);
            
            const imageData = tempCtx.getImageData(0, 0, scaledW, scaledH);
            const data = imageData.data;

            const grid = [];
            const usedColors = new Map();

            for (let y = 0; y < th; y++) {
                const row = [];
                for (let x = 0; x < tw; x++) {
                    const gx = x - offsetX;
                    const gy = y - offsetY;
                    
                    if (gx >= 0 && gx < scaledW && gy >= 0 && gy < scaledH) {
                        const i = (gy * scaledW + gx) * 4;
                        const r = data[i];
                        const g = data[i + 1];
                        const b = data[i + 2];
                        const a = data[i + 3];
                        
                        if (a < 128) {
                            row.push(null);
                        } else {
                            const color = findClosestColor([r, g, b]);
                            row.push(color);
                            usedColors.set(color.id, color);
                        }
                    } else {
                        row.push(null);
                    }
                }
                grid.push(row);
            }

            drawCanvas(grid, w, h, usedColors);
        }

        function drawCanvas(grid, width, height, usedColors) {
            const paddingLeft = 40;
            const paddingTop = 35;
            const canvasWidth = paddingLeft + width * cellSize;
            const canvasHeight = paddingTop + height * cellSize;

            const canvas = document.getElementById("mainCanvas");
            canvas.width = canvasWidth;
            canvas.height = canvasHeight;
            const ctx = canvas.getContext("2d");

            ctx.fillStyle = "#1a1a1a";
            ctx.fillRect(0, 0, canvasWidth, canvasHeight);

            for (let y = 0; y <= height; y++) {
                const py = paddingTop + y * cellSize;
                ctx.beginPath();
                ctx.strokeStyle = y % 5 === 0 ? "#ff0000" : "#ffffff";
                ctx.lineWidth = y % 5 === 0 ? 2 : 1;
                ctx.moveTo(paddingLeft, py);
                ctx.lineTo(paddingLeft + width * cellSize, py);
                ctx.stroke();
            }

            for (let x = 0; x <= width; x++) {
                const px = paddingLeft + x * cellSize;
                ctx.beginPath();
                ctx.strokeStyle = x % 5 === 0 ? "#ff0000" : "#ffffff";
                ctx.lineWidth = x % 5 === 0 ? 2 : 1;
                ctx.moveTo(px, paddingTop);
                ctx.lineTo(px, paddingTop + height * cellSize);
                ctx.stroke();
            }

            ctx.fillStyle = "#ffffff";
            ctx.font = "12px Arial";
            ctx.textAlign = "center";
            
            for (let x = 0; x < width; x++) {
                const px = paddingLeft + x * cellSize + cellSize / 2;
                if (x % 5 === 0) {
                    ctx.fillText(String(x + 1), px, 20);
                }
            }

            ctx.textAlign = "right";
            for (let y = 0; y < height; y++) {
                const py = paddingTop + y * cellSize + cellSize / 2 + 4;
                if (y % 5 === 0) {
                    ctx.fillText(String(y + 1), paddingLeft - 8, py);
                }
            }

            const labelFontSize = Math.max(8, cellSize / 3);
            ctx.font = `${labelFontSize}px Arial`;
            ctx.textAlign = "left";

            for (let y = 0; y < height; y++) {
                for (let x = 0; x < width; x++) {
                    const color = grid[y][x];
                    if (color) {
                        const px = paddingLeft + x * cellSize;
                        const py = paddingTop + y * cellSize;
                        
                        ctx.fillStyle = color.hex;
                        ctx.fillRect(px + 1, py + 1, cellSize - 2, cellSize - 2);
                        
                        ctx.fillStyle = getContrastColor(color.hex);
                        ctx.fillText(color.id, px + 2, py + labelFontSize + 2);
                    }
                }
            }

            drawLegend(usedColors);
            document.getElementById("downloadBtn").disabled = false;
        }

        function drawLegend(usedColors) {
            const legend = document.getElementById("legend");
            legend.innerHTML = "";
            
            const sortedColors = Array.from(usedColors.values()).sort((a, b) => a.id.localeCompare(b.id));
            
            sortedColors.forEach(color => {
                const item = document.createElement("div");
                item.className = "legend-item";
                
                const colorBox = document.createElement("div");
                colorBox.className = "legend-color";
                colorBox.style.backgroundColor = color.hex;
                
                const text = document.createElement("span");
                text.className = "legend-text";
                text.textContent = `${color.id} ${color.name}`;
                
                item.appendChild(colorBox);
                item.appendChild(text);
                legend.appendChild(item);
            });
            
            legend.style.display = "flex";
        }

        async function processImage() {
            if (!selectedFile) return;

            const btn = document.getElementById("generateBtn");
            const btnText = document.getElementById("btnText");
            const loading = document.getElementById("loading");
            
            btn.disabled = true;
            btnText.style.display = "none";
            loading.style.display = "inline-block";

            try {
                const formData = new FormData();
                formData.append("image", selectedFile);
                formData.append("remove_bg", document.getElementById("removeBg").checked);
                formData.append("cartoonize", document.getElementById("cartoonize").checked);

                const response = await fetch("/api/process", {
                    method: "POST",
                    body: formData
                });

                if (!response.ok) {
                    const error = await response.json();
                    throw new Error(error.error || "处理失败");
                }

                const blob = await response.blob();
                processedImage = URL.createObjectURL(blob);
                await generatePattern();
            } catch (error) {
                alert(error.message || "处理图片时发生错误，请重试");
            } finally {
                btn.disabled = false;
                btnText.style.display = "inline";
                loading.style.display = "none";
            }
        }

        function downloadPNG() {
            const canvas = document.getElementById("mainCanvas");
            const link = document.createElement("a");
            link.download = `perler-pattern-${Date.now()}.png`;
            link.href = canvas.toDataURL("image/png");
            link.click();
        }

        document.getElementById("uploadArea").addEventListener("click", () => {
            document.getElementById("fileInput").click();
        });

        document.getElementById("fileInput").addEventListener("change", (e) => {
            const file = e.target.files[0];
            if (file) {
                selectedFile = file;
                const preview = document.getElementById("previewImg");
                preview.src = URL.createObjectURL(file);
                preview.style.display = "block";
                document.getElementById("generateBtn").disabled = false;
            }
        });

        document.getElementById("uploadArea").addEventListener("dragover", (e) => {
            e.preventDefault();
            document.getElementById("uploadArea").classList.add("dragover");
        });

        document.getElementById("uploadArea").addEventListener("dragleave", () => {
            document.getElementById("uploadArea").classList.remove("dragover");
        });

        document.getElementById("uploadArea").addEventListener("drop", (e) => {
            e.preventDefault();
            document.getElementById("uploadArea").classList.remove("dragover");
            
            const file = e.dataTransfer.files[0];
            if (file && file.type.startsWith("image/")) {
                selectedFile = file;
                const preview = document.getElementById("previewImg");
                preview.src = URL.createObjectURL(file);
                preview.style.display = "block";
                document.getElementById("generateBtn").disabled = false;
            }
        });

        document.getElementById("presetSelect").addEventListener("change", (e) => {
            const preset = e.target.value;
            document.getElementById("presetDesc").textContent = PRESETS[preset].desc;
            
            if (preset === "custom") {
                document.getElementById("customSize").classList.remove("hidden");
            } else {
                document.getElementById("customSize").classList.add("hidden");
            }
            updateCmDisplay();
        });

        document.getElementById("customEnabled").addEventListener("change", updateCmDisplay);
        document.getElementById("customWidth").addEventListener("input", updateCmDisplay);
        document.getElementById("customHeight").addEventListener("input", updateCmDisplay);

        document.getElementById("generateBtn").addEventListener("click", processImage);
        document.getElementById("downloadBtn").addEventListener("click", downloadPNG);

        document.getElementById("presetDesc").textContent = PRESETS["standard"].desc;
    </script>
</body>
</html>
"""

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)