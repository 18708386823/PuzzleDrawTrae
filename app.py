#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拼豆图纸生成器 Web 应用
依赖: pip install fastapi uvicorn pillow rembg tencentcloud-sdk-python python-multipart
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
        error_msg = e.detail if isinstance(e.detail, str) else json.dumps(e.detail)
        return Response(content=error_msg, media_type="application/json", status_code=e.status_code)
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
        .container { max-width: 1000px; margin: 0 auto; }
        .card { background: white; border-radius: 16px; padding: 24px; margin-bottom: 20px; box-shadow: 0 10px 40px rgba(0,0,0,0.15); }
        .card h2 { color: #333; margin-bottom: 20px; font-size: 1.25rem; display: flex; align-items: center; gap: 8px; }
        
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
        .preset-select { width: 100%; padding: 12px 16px; border: 2px solid #e0e0e0; border-radius: 8px; font-size: 1rem; background: white; cursor: pointer; }
        .preset-desc { background: #f8f9ff; border-left: 4px solid #667eea; padding: 12px 16px; margin-top: 12px; border-radius: 0 8px 8px 0; }
        .preset-desc .title { font-weight: 600; color: #333; margin-bottom: 4px; }
        .preset-desc .desc { color: #666; font-size: 0.9rem; }
        
        .custom-size { margin-top: 16px; padding: 16px; background: #f8f9fa; border-radius: 8px; }
        .custom-size.hidden { display: none; }
        .custom-size label { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
        .custom-size .inputs { display: flex; gap: 12px; align-items: center; }
        .custom-size input[type="number"] { width: 100px; padding: 10px 14px; border: 2px solid #e0e0e0; border-radius: 6px; font-size: 1rem; }
        .custom-size .cm-display { color: #666; font-size: 0.9rem; margin-top: 12px; padding: 8px 12px; background: white; border-radius: 4px; }
        
        .btn { display: inline-flex; align-items: center; justify-content: center; padding: 14px 32px; border: none; border-radius: 8px; font-size: 1rem; font-weight: 600; cursor: pointer; transition: all 0.3s; }
        .btn-primary { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; }
        .btn-primary:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(102,126,234,0.4); }
        .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
        .btn-secondary { background: #f0f0f0; color: #333; }
        .btn-secondary:hover { background: #e0e0e0; }
        
        .canvas-wrapper { overflow-x: auto; overflow-y: hidden; margin-top: 16px; border: 2px solid #e0e0e0; border-radius: 8px; background: #1a1a1a; }
        .canvas-container { display: inline-block; }
        canvas { display: block; max-width: 100%; }
        
        .legend { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 16px; padding: 16px; background: #f8f9fa; border-radius: 8px; }
        .legend-item { display: flex; align-items: center; gap: 8px; padding: 6px 10px; background: white; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
        .legend-color { width: 22px; height: 22px; border-radius: 4px; }
        .legend-text { font-size: 0.85rem; color: #333; }
        
        .loading-spinner { display: inline-block; width: 20px; height: 20px; border: 2px solid #fff; border-top-color: transparent; border-radius: 50%; animation: spin 0.8s linear infinite; }
        @keyframes spin { to { transform: rotate(360deg); } }
        
        .actions { display: flex; gap: 12px; margin-top: 16px; }
        
        .info-box { background: #fff3cd; border: 1px solid #ffeeba; border-radius: 8px; padding: 12px; margin-top: 16px; font-size: 0.9rem; color: #856404; }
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
                <option value="standard">标准小板 (52×52)</option>
                <option value="medium">中板 (78×78)</option>
                <option value="large">超大板 (104×104)</option>
                <option value="long">长方形长条板 (52×104)</option>
                <option value="mini15">迷你小方板 15×15</option>
                <option value="mini20">迷你小方板 20×20</option>
                <option value="mini30">迷你小方板 30×30</option>
                <option value="custom">自定义尺寸</option>
            </select>
            <div id="presetDesc" class="preset-desc">
                <div class="title">标准小板</div>
                <div class="desc">尺寸：52×52格（约14cm×14cm），适合钥匙扣、冰箱贴等，新手入门首选</div>
            </div>
            
            <div id="customSize" class="custom-size hidden">
                <div class="inputs">
                    <input type="number" id="customWidth" min="5" max="200" value="52" placeholder="宽度（格）">
                    <span style="font-size: 1.2rem; color: #999;">×</span>
                    <input type="number" id="customHeight" min="5" max="200" value="52" placeholder="高度（格）">
                </div>
                <div id="cmDisplay" class="cm-display">一格0.26cm，当前约 13.52cm × 13.52cm</div>
            </div>
            
            <div class="info-box">
                💡 提示：单颗豆子直径2.6mm，一格=0.26cm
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
            <div class="canvas-wrapper">
                <div class="canvas-container">
                    <canvas id="mainCanvas"></canvas>
                </div>
            </div>
            <div id="legend" class="legend" style="display: none;"></div>
            <div class="actions">
                <button id="downloadBtn" class="btn btn-secondary" disabled>下载 PNG</button>
            </div>
        </div>
    </div>

    <script>
        const PALETTE = [
            {"id":"A1","name":"黄系","hex":"#FAF4C8","rgb":[250,244,200]},{"id":"A2","name":"黄系","hex":"#FFFFD5","rgb":[255,255,213]},{"id":"A3","name":"黄系","hex":"#FEFF8B","rgb":[254,255,139]},{"id":"A4","name":"黄系","hex":"#FBED56","rgb":[251,237,86]},{"id":"A5","name":"黄系","hex":"#F4D738","rgb":[244,215,56]},
            {"id":"A6","name":"橙黄","hex":"#FEAC4C","rgb":[254,172,76]},{"id":"A7","name":"橙黄","hex":"#FE8B4C","rgb":[254,139,76]},{"id":"A8","name":"黄系","hex":"#FFDA45","rgb":[255,218,69]},{"id":"A9","name":"橙黄","hex":"#FF995B","rgb":[255,153,91]},{"id":"A10","name":"橙黄","hex":"#F77C31","rgb":[247,124,49]},
            {"id":"A11","name":"浅黄","hex":"#FFDD99","rgb":[255,221,153]},{"id":"A12","name":"橙红","hex":"#FE9F72","rgb":[254,159,114]},{"id":"A13","name":"橙黄","hex":"#FFC365","rgb":[255,195,101]},{"id":"A14","name":"红系","hex":"#FD543D","rgb":[253,84,61]},{"id":"A15","name":"黄系","hex":"#FFF365","rgb":[255,243,101]},
            {"id":"A16","name":"黄系","hex":"#FFFF9F","rgb":[255,255,159]},{"id":"A17","name":"黄系","hex":"#FFE36E","rgb":[255,227,110]},{"id":"A18","name":"橙黄","hex":"#FEBE7D","rgb":[254,190,125]},{"id":"A19","name":"粉红","hex":"#FD7C72","rgb":[253,124,114]},{"id":"A20","name":"黄系","hex":"#FFD568","rgb":[255,213,104]},
            {"id":"A21","name":"浅黄","hex":"#FFE395","rgb":[255,227,149]},{"id":"A22","name":"黄绿","hex":"#F4F57D","rgb":[244,245,125]},{"id":"A23","name":"肤色","hex":"#E6C9B7","rgb":[230,201,183]},{"id":"A24","name":"黄绿","hex":"#F7F8A2","rgb":[247,248,162]},{"id":"A25","name":"橙黄","hex":"#FFD67D","rgb":[255,214,125]},
            {"id":"A26","name":"黄系","hex":"#FFC830","rgb":[255,200,48]},{"id":"B1","name":"黄绿","hex":"#E6EE31","rgb":[230,238,49]},{"id":"B2","name":"绿系","hex":"#63F347","rgb":[99,243,71]},{"id":"B3","name":"绿系","hex":"#9EF780","rgb":[158,247,128]},{"id":"B4","name":"绿系","hex":"#5DE035","rgb":[93,224,53]},
            {"id":"B5","name":"绿系","hex":"#35E352","rgb":[53,227,82]},{"id":"B6","name":"青绿","hex":"#65E2A6","rgb":[101,226,166]},{"id":"B7","name":"青绿","hex":"#3DAF80","rgb":[61,175,128]},{"id":"B8","name":"绿系","hex":"#1C9C4F","rgb":[28,156,79]},{"id":"B9","name":"深绿","hex":"#27523A","rgb":[39,82,58]},
            {"id":"B10","name":"青绿","hex":"#95D3C2","rgb":[149,211,194]},{"id":"B11","name":"深绿","hex":"#5D722A","rgb":[93,114,42]},{"id":"B12","name":"深绿","hex":"#166F41","rgb":[22,111,65]},{"id":"B13","name":"黄绿","hex":"#CAEB7B","rgb":[202,235,123]},{"id":"B14","name":"黄绿","hex":"#ADE946","rgb":[173,233,70]},
            {"id":"B15","name":"深绿","hex":"#2E5132","rgb":[46,81,50]},{"id":"B16","name":"浅绿","hex":"#C5ED9C","rgb":[197,237,156]},{"id":"B17","name":"黄绿","hex":"#9BB13A","rgb":[155,177,58]},{"id":"B18","name":"黄绿","hex":"#E6EE49","rgb":[230,238,73]},{"id":"B19","name":"青绿","hex":"#24B88C","rgb":[36,184,140]},
            {"id":"B20","name":"浅绿","hex":"#C2F0CC","rgb":[194,240,204]},{"id":"B21","name":"青绿","hex":"#156A6B","rgb":[21,106,107]},{"id":"B22","name":"深青","hex":"#0B3C43","rgb":[11,60,67]},{"id":"B23","name":"深绿","hex":"#303A21","rgb":[48,58,33]},{"id":"B24","name":"浅绿","hex":"#EEFCA5","rgb":[238,252,165]},
            {"id":"B25","name":"青绿","hex":"#4E846D","rgb":[78,132,109]},{"id":"B26","name":"黄绿","hex":"#8D7A35","rgb":[141,122,53]},{"id":"B27","name":"浅绿","hex":"#CCE1AF","rgb":[204,225,175]},{"id":"B28","name":"青绿","hex":"#9EE5B9","rgb":[158,229,185]},{"id":"B29","name":"黄绿","hex":"#C5E254","rgb":[197,226,84]},
            {"id":"B30","name":"浅绿","hex":"#E2FCB1","rgb":[226,252,177]},{"id":"B31","name":"浅绿","hex":"#B0E792","rgb":[176,231,146]},{"id":"B32","name":"黄绿","hex":"#9CAB5A","rgb":[156,171,90]},{"id":"C1","name":"浅青","hex":"#E8FFE7","rgb":[232,255,231]},{"id":"C2","name":"浅青","hex":"#A9F9FC","rgb":[169,249,252]},
            {"id":"C3","name":"浅蓝","hex":"#A0E2FB","rgb":[160,226,251]},{"id":"C4","name":"蓝系","hex":"#41CCFF","rgb":[65,204,255]},{"id":"C5","name":"蓝系","hex":"#01ACEB","rgb":[1,172,235]},{"id":"C6","name":"蓝系","hex":"#50AAF0","rgb":[80,170,240]},{"id":"C7","name":"蓝系","hex":"#3677D2","rgb":[54,119,210]},
            {"id":"C8","name":"深蓝","hex":"#0F54C0","rgb":[15,84,192]},{"id":"C9","name":"深蓝","hex":"#324BCA","rgb":[50,75,202]},{"id":"C10","name":"蓝系","hex":"#3EBCE2","rgb":[62,188,226]},{"id":"C11","name":"青系","hex":"#28DDDE","rgb":[40,221,222]},{"id":"C12","name":"深蓝","hex":"#1C334D","rgb":[28,51,77]},
            {"id":"C13","name":"浅蓝","hex":"#CDE8FF","rgb":[205,232,255]},{"id":"C14","name":"浅青","hex":"#D5FDFF","rgb":[213,253,255]},{"id":"C15","name":"青系","hex":"#22C4C6","rgb":[34,196,198]},{"id":"C16","name":"深蓝","hex":"#1557A8","rgb":[21,87,168]},{"id":"C17","name":"蓝系","hex":"#04D1F6","rgb":[4,209,246]},
            {"id":"C18","name":"深蓝","hex":"#1D3344","rgb":[29,51,68]},{"id":"C19","name":"青系","hex":"#1887A2","rgb":[24,135,162]},{"id":"C20","name":"深蓝","hex":"#176DAF","rgb":[23,109,175]},{"id":"C21","name":"浅蓝","hex":"#BEDDFF","rgb":[190,221,255]},{"id":"C22","name":"青系","hex":"#67B4BE","rgb":[103,180,190]},
            {"id":"C23","name":"浅蓝","hex":"#C8E2FF","rgb":[200,226,255]},{"id":"C24","name":"蓝系","hex":"#7CC4FF","rgb":[124,196,255]},{"id":"C25","name":"青系","hex":"#A9E5E5","rgb":[169,229,229]},{"id":"C26","name":"蓝系","hex":"#3CAED8","rgb":[60,174,216]},{"id":"C27","name":"浅紫","hex":"#D3DFFA","rgb":[211,223,250]},
            {"id":"C28","name":"浅蓝","hex":"#BBCFED","rgb":[187,207,237]},{"id":"C29","name":"深蓝","hex":"#34488E","rgb":[52,72,142]},{"id":"D1","name":"紫系","hex":"#AEB4F2","rgb":[174,180,242]},{"id":"D2","name":"紫系","hex":"#858EDD","rgb":[133,142,221]},{"id":"D3","name":"紫系","hex":"#2F54AF","rgb":[47,84,175]},
            {"id":"D4","name":"深紫","hex":"#182A84","rgb":[24,42,132]},{"id":"D5","name":"紫系","hex":"#B843C5","rgb":[184,67,197]},{"id":"D6","name":"紫系","hex":"#AC7BDE","rgb":[172,123,222]},{"id":"D7","name":"紫系","hex":"#8854B3","rgb":[136,84,179]},{"id":"D8","name":"浅紫","hex":"#E2D3FF","rgb":[226,211,255]},
            {"id":"D9","name":"粉紫","hex":"#D5B9F8","rgb":[213,185,248]},{"id":"D10","name":"深紫","hex":"#361851","rgb":[54,24,81]},{"id":"D11","name":"浅紫","hex":"#B9BAE1","rgb":[185,186,225]},{"id":"D12","name":"粉紫","hex":"#DE9AD4","rgb":[222,154,212]},{"id":"D13","name":"紫红","hex":"#B90095","rgb":[185,0,149]},
            {"id":"D14","name":"紫系","hex":"#8B279B","rgb":[139,39,155]},{"id":"D15","name":"深紫","hex":"#2F1F90","rgb":[47,31,144]},{"id":"D16","name":"浅紫","hex":"#E3E1EE","rgb":[227,225,238]},{"id":"D17","name":"浅紫","hex":"#C4D4F6","rgb":[196,212,246]},{"id":"D18","name":"紫系","hex":"#A45EC7","rgb":[164,94,199]},
            {"id":"D19","name":"粉紫","hex":"#D8C3D7","rgb":[216,195,215]},{"id":"D20","name":"紫系","hex":"#9C32B2","rgb":[156,50,178]},{"id":"D21","name":"紫红","hex":"#9A009B","rgb":[154,0,155]},{"id":"D22","name":"深紫","hex":"#333A95","rgb":[51,58,149]},{"id":"D23","name":"浅紫","hex":"#EBDAFC","rgb":[235,218,252]},
            {"id":"D24","name":"黄绿","hex":"#778600","rgb":[119,134,0]},{"id":"D25","name":"紫系","hex":"#494FC7","rgb":[73,79,199]},{"id":"D26","name":"粉紫","hex":"#DFC2F8","rgb":[223,194,248]},{"id":"E1","name":"粉系","hex":"#FDD3CC","rgb":[253,211,204]},{"id":"E2","name":"粉系","hex":"#FEC0DF","rgb":[254,192,223]},
            {"id":"E3","name":"粉系","hex":"#FFB7E7","rgb":[255,183,231]},{"id":"E4","name":"粉系","hex":"#E8649E","rgb":[232,100,158]},{"id":"E5","name":"粉系","hex":"#F551A2","rgb":[245,81,162]},{"id":"E6","name":"粉红","hex":"#F13D74","rgb":[241,61,116]},{"id":"E7","name":"粉红","hex":"#C63478","rgb":[198,52,120]},
            {"id":"E8","name":"粉系","hex":"#FFDBE9","rgb":[255,219,233]},{"id":"E9","name":"粉紫","hex":"#E970CC","rgb":[233,112,204]},{"id":"E10","name":"粉红","hex":"#D33793","rgb":[211,55,147]},{"id":"E11","name":"肉色","hex":"#FCDDD2","rgb":[252,221,210]},{"id":"E12","name":"粉系","hex":"#F78FC3","rgb":[247,143,195]},
            {"id":"E13","name":"紫红","hex":"#B5006D","rgb":[181,0,109]},{"id":"E14","name":"肉色","hex":"#FFD1BA","rgb":[255,209,186]},{"id":"E15","name":"粉系","hex":"#F8C7C9","rgb":[248,199,201]},{"id":"E16","name":"肉色","hex":"#FFF3EB","rgb":[255,243,235]},{"id":"E17","name":"粉系","hex":"#FFE2EA","rgb":[255,226,234]},
            {"id":"E18","name":"粉系","hex":"#FFC7DB","rgb":[255,199,219]},{"id":"E19","name":"粉系","hex":"#FEBAD5","rgb":[254,186,213]},{"id":"E20","name":"灰粉","hex":"#D8C7D1","rgb":[216,199,209]},{"id":"E21","name":"灰粉","hex":"#BD9DA1","rgb":[189,157,161]},{"id":"E22","name":"灰粉","hex":"#B785A1","rgb":[183,133,161]},
            {"id":"E23","name":"灰紫","hex":"#937A8D","rgb":[147,122,141]},{"id":"E24","name":"粉紫","hex":"#E1BCE8","rgb":[225,188,232]},{"id":"F1","name":"橙红","hex":"#FD957B","rgb":[253,149,123]},{"id":"F2","name":"红系","hex":"#FC3D46","rgb":[252,61,70]},{"id":"F3","name":"红系","hex":"#F74941","rgb":[247,73,65]},
            {"id":"F4","name":"红系","hex":"#FC283C","rgb":[252,40,60]},{"id":"F5","name":"红系","hex":"#E7002F","rgb":[231,0,47]},{"id":"F6","name":"深红","hex":"#943630","rgb":[148,54,48]},{"id":"F7","name":"深红","hex":"#971937","rgb":[151,25,55]},{"id":"F8","name":"深红","hex":"#BC0028","rgb":[188,0,40]},
            {"id":"F9","name":"玫红","hex":"#E2677A","rgb":[226,103,122]},{"id":"F10","name":"棕系","hex":"#8A4526","rgb":[138,69,38]},{"id":"F11","name":"深红","hex":"#5A2121","rgb":[90,33,33]},{"id":"F12","name":"粉红","hex":"#FD4E6A","rgb":[253,78,106]},{"id":"F13","name":"红系","hex":"#F35744","rgb":[243,87,68]},
            {"id":"F14","name":"粉系","hex":"#FFA9AD","rgb":[255,169,173]},{"id":"F15","name":"红系","hex":"#D30022","rgb":[211,0,34]},{"id":"F16","name":"肉色","hex":"#FEC2A6","rgb":[254,194,166]},{"id":"F17","name":"橙棕","hex":"#E69C79","rgb":[230,156,121]},{"id":"F18","name":"棕系","hex":"#D37C46","rgb":[211,124,70]},
            {"id":"F19","name":"红棕","hex":"#C1444A","rgb":[193,68,74]},{"id":"F20","name":"灰粉","hex":"#CD9391","rgb":[205,147,145]},{"id":"F21","name":"粉系","hex":"#F7B4C6","rgb":[247,180,198]},{"id":"F22","name":"粉系","hex":"#FDC0D0","rgb":[253,192,208]},{"id":"F23","name":"橙红","hex":"#F67E66","rgb":[246,126,102]},
            {"id":"F24","name":"粉橙","hex":"#E698AA","rgb":[230,152,170]},{"id":"F25","name":"红系","hex":"#E54B4F","rgb":[229,75,79]},{"id":"G1","name":"肉色","hex":"#FFE2CE","rgb":[255,226,206]},{"id":"G2","name":"肉色","hex":"#FFC4AA","rgb":[255,196,170]},{"id":"G3","name":"肉色","hex":"#F4C3A5","rgb":[244,195,165]},
            {"id":"G4","name":"棕黄","hex":"#E1B383","rgb":[225,179,131]},{"id":"G5","name":"棕黄","hex":"#EDB045","rgb":[237,176,69]},{"id":"G6","name":"金系","hex":"#E99C17","rgb":[233,156,23]},{"id":"G7","name":"棕系","hex":"#9D5B3E","rgb":[157,91,62]},{"id":"G8","name":"深棕","hex":"#753832","rgb":[117,56,50]},
            {"id":"G9","name":"棕黄","hex":"#E6B483","rgb":[230,180,131]},{"id":"G10","name":"棕黄","hex":"#D98C39","rgb":[217,140,57]},{"id":"G11","name":"浅棕","hex":"#E0C593","rgb":[224,197,147]},{"id":"G12","name":"肉色","hex":"#FFC890","rgb":[255,200,144]},{"id":"G13","name":"棕系","hex":"#B7714A","rgb":[183,113,74]},
            {"id":"G14","name":"棕系","hex":"#8D614C","rgb":[141,97,76]},{"id":"G15","name":"浅黄","hex":"#FCF9E0","rgb":[252,249,224]},{"id":"G16","name":"肉色","hex":"#F2D9BA","rgb":[242,217,186]},{"id":"G17","name":"深棕","hex":"#78524B","rgb":[120,82,75]},{"id":"G18","name":"肉色","hex":"#FFE4CC","rgb":[255,228,204]},
            {"id":"G19","name":"橙棕","hex":"#E07935","rgb":[224,121,53]},{"id":"G20","name":"深棕","hex":"#A94023","rgb":[169,64,35]},{"id":"G21","name":"棕系","hex":"#B88558","rgb":[184,133,88]},{"id":"H1","name":"白系","hex":"#FDFBFF","rgb":[253,251,255]},{"id":"H2","name":"白系","hex":"#FEFFFF","rgb":[254,255,255]},
            {"id":"H3","name":"灰系","hex":"#B6B1BA","rgb":[182,177,186]},{"id":"H4","name":"灰系","hex":"#89858C","rgb":[137,133,140]},{"id":"H5","name":"深灰","hex":"#48464E","rgb":[72,70,78]},{"id":"H6","name":"深灰","hex":"#2F2B2F","rgb":[47,43,47]},{"id":"H7","name":"黑系","hex":"#000000","rgb":[0,0,0]},
            {"id":"H8","name":"灰粉","hex":"#E7D6DB","rgb":[231,214,219]},{"id":"H9","name":"白系","hex":"#EDEDED","rgb":[237,237,237]},{"id":"H10","name":"白系","hex":"#EEE9EA","rgb":[238,233,234]},{"id":"H11","name":"灰系","hex":"#CECDD5","rgb":[206,205,213]},{"id":"H12","name":"白系","hex":"#FFF5ED","rgb":[255,245,237]},
            {"id":"H13","name":"浅黄","hex":"#F5ECD2","rgb":[245,236,210]},{"id":"H14","name":"灰系","hex":"#CFD7D3","rgb":[207,215,211]},{"id":"H15","name":"灰系","hex":"#98A6A8","rgb":[152,166,168]},{"id":"H16","name":"黑系","hex":"#1D1414","rgb":[29,20,20]},{"id":"H17","name":"白系","hex":"#F1EDED","rgb":[241,237,237]},
            {"id":"H18","name":"白系","hex":"#FFFDF0","rgb":[255,253,240]},{"id":"H19","name":"白系","hex":"#F6EFE2","rgb":[246,239,226]},{"id":"H20","name":"灰系","hex":"#949FA3","rgb":[148,159,163]},{"id":"H21","name":"浅黄","hex":"#FFFBE1","rgb":[255,251,225]},{"id":"H22","name":"灰系","hex":"#CACAD4","rgb":[202,202,212]},
            {"id":"H23","name":"灰绿","hex":"#9A9D94","rgb":[154,157,148]},{"id":"M1","name":"灰绿","hex":"#BCC6B8","rgb":[188,198,184]},{"id":"M2","name":"灰绿","hex":"#8AA386","rgb":[138,163,134]},{"id":"M3","name":"灰青","hex":"#697D80","rgb":[105,125,128]},{"id":"M4","name":"米黄","hex":"#E3D2BC","rgb":[227,210,188]},
            {"id":"M5","name":"黄绿","hex":"#D0CCAA","rgb":[208,204,170]},{"id":"M6","name":"黄绿","hex":"#B0A782","rgb":[176,167,130]},{"id":"M7","name":"灰粉","hex":"#B4A497","rgb":[180,164,151]},{"id":"M8","name":"红棕","hex":"#B38281","rgb":[179,130,129]},{"id":"M9","name":"棕系","hex":"#A58767","rgb":[165,135,103]},
            {"id":"M10","name":"灰粉","hex":"#C5B2BC","rgb":[197,178,188]},{"id":"M11","name":"灰紫","hex":"#9F7594","rgb":[159,117,148]},{"id":"M12","name":"深棕","hex":"#644749","rgb":[100,71,73]},{"id":"M13","name":"棕橙","hex":"#D19066","rgb":[209,144,102]},{"id":"M14","name":"红棕","hex":"#C77362","rgb":[199,115,98]},
            {"id":"M15","name":"灰绿","hex":"#757D78","rgb":[117,125,120]},{"id":"P1","name":"白系","hex":"#FCF7F8","rgb":[252,247,248]},{"id":"P2","name":"灰系","hex":"#B0A9AC","rgb":[176,169,172]},{"id":"P3","name":"浅绿","hex":"#AFDCAB","rgb":[175,220,171]},{"id":"P4","name":"粉系","hex":"#FEA49F","rgb":[254,164,159]},
            {"id":"P5","name":"橙棕","hex":"#EE8C3E","rgb":[238,140,62]},{"id":"P6","name":"青绿","hex":"#5FD0A7","rgb":[95,208,167]},{"id":"P7","name":"橙粉","hex":"#EB9270","rgb":[235,146,112]},{"id":"P8","name":"黄系","hex":"#F0D958","rgb":[240,217,88]},{"id":"P9","name":"灰系","hex":"#D9D9D9","rgb":[217,217,217]},
            {"id":"P10","name":"紫系","hex":"#D9C7EA","rgb":[217,199,234]},{"id":"P11","name":"浅黄","hex":"#F3ECC9","rgb":[243,236,201]},{"id":"P12","name":"浅青","hex":"#E6EEF2","rgb":[230,238,242]},{"id":"P13","name":"浅蓝","hex":"#AACBEF","rgb":[170,203,239]},{"id":"P14","name":"青系","hex":"#337680","rgb":[51,118,128]},
            {"id":"P15","name":"绿系","hex":"#668575","rgb":[102,133,117]},{"id":"P16","name":"橙黄","hex":"#FEBF45","rgb":[254,191,69]},{"id":"P17","name":"橙黄","hex":"#FEA324","rgb":[254,163,36]},{"id":"P18","name":"粉橙","hex":"#FEB89F","rgb":[254,184,159]},{"id":"P19","name":"浅黄","hex":"#FFFEEC","rgb":[255,254,236]},
            {"id":"P20","name":"粉系","hex":"#FEBECF","rgb":[254,190,207]},{"id":"P21","name":"粉系","hex":"#ECBEBF","rgb":[236,190,191]},{"id":"P22","name":"肉色","hex":"#E4A89F","rgb":[228,168,159]},{"id":"P23","name":"红棕","hex":"#A56268","rgb":[165,98,104]},{"id":"Q1","name":"粉紫","hex":"#F2A5E8","rgb":[242,165,232]},
            {"id":"Q2","name":"黄绿","hex":"#E9EC91","rgb":[233,236,145]},{"id":"Q3","name":"黄系","hex":"#FFFF00","rgb":[255,255,0]},{"id":"Q4","name":"粉系","hex":"#FFEBFA","rgb":[255,235,250]},{"id":"Q5","name":"青系","hex":"#76CEDE","rgb":[118,206,222]},{"id":"R1","name":"红系","hex":"#D50D21","rgb":[213,13,33]},
            {"id":"R2","name":"粉红","hex":"#F92F83","rgb":[249,47,131]},{"id":"R3","name":"橙系","hex":"#FD8324","rgb":[253,131,36]},{"id":"R4","name":"黄系","hex":"#F8EC31","rgb":[248,236,49]},{"id":"R5","name":"绿系","hex":"#35C75B","rgb":[53,199,91]},{"id":"R6","name":"青系","hex":"#238891","rgb":[35,136,145]},
            {"id":"R7","name":"蓝系","hex":"#19779D","rgb":[25,119,157]},{"id":"R8","name":"蓝系","hex":"#1A60C3","rgb":[26,96,195]},{"id":"R9","name":"紫系","hex":"#9A56B4","rgb":[154,86,180]},{"id":"R10","name":"黄系","hex":"#FFDB4C","rgb":[255,219,76]},{"id":"R11","name":"粉系","hex":"#FFEBFA","rgb":[255,235,250]},
            {"id":"R12","name":"灰系","hex":"#D8D5CE","rgb":[216,213,206]},{"id":"R13","name":"深灰","hex":"#55514C","rgb":[85,81,76]},{"id":"R14","name":"青系","hex":"#9FE4DF","rgb":[159,228,223]},{"id":"R15","name":"蓝系","hex":"#77CEE9","rgb":[119,206,233]},{"id":"R16","name":"青系","hex":"#3ECFCA","rgb":[62,207,202]},
            {"id":"R17","name":"绿系","hex":"#4A867A","rgb":[74,134,122]},{"id":"R18","name":"绿系","hex":"#7FCD9D","rgb":[127,205,157]},{"id":"R19","name":"黄绿","hex":"#CDE55D","rgb":[205,229,93]},{"id":"R20","name":"肉色","hex":"#E8C7B4","rgb":[232,199,180]},{"id":"R21","name":"棕系","hex":"#AD6F3C","rgb":[173,111,60]},
            {"id":"R22","name":"深棕","hex":"#6C372F","rgb":[108,55,47]},{"id":"R23","name":"橙黄","hex":"#FEB872","rgb":[254,184,114]},{"id":"R24","name":"粉系","hex":"#F3C1C0","rgb":[243,193,192]},{"id":"R25","name":"红棕","hex":"#C9675E","rgb":[201,103,94]},{"id":"R26","name":"紫粉","hex":"#D293BE","rgb":[210,147,190]},
            {"id":"R27","name":"粉紫","hex":"#EA8CB1","rgb":[234,140,177]},{"id":"R28","name":"紫系","hex":"#9C87D6","rgb":[156,135,214]},{"id":"T1","name":"白系","hex":"#FFFFFF","rgb":[255,255,255]},{"id":"Y1","name":"粉系","hex":"#FD6FB4","rgb":[253,111,180]},{"id":"Y2","name":"橙粉","hex":"#FEB481","rgb":[254,180,129]},
            {"id":"Y3","name":"绿系","hex":"#D7FAA0","rgb":[215,250,160]},{"id":"Y4","name":"蓝系","hex":"#8BDBFA","rgb":[139,219,250]},{"id":"Y5","name":"紫系","hex":"#E987EA","rgb":[233,135,234]},{"id":"ZG1","name":"粉灰","hex":"#DAABB3","rgb":[218,171,179]},{"id":"ZG2","name":"棕灰","hex":"#D6AA87","rgb":[214,170,135]},
            {"id":"ZG3","name":"黄绿","hex":"#C1BD8D","rgb":[193,189,141]},{"id":"ZG4","name":"紫灰","hex":"#96869F","rgb":[150,134,159]},{"id":"ZG5","name":"蓝灰","hex":"#8490A6","rgb":[132,144,166]},{"id":"ZG6","name":"蓝系","hex":"#94BFE2","rgb":[148,191,226]},{"id":"ZG7","name":"粉紫","hex":"#E2A9D2","rgb":[226,169,210]},
            {"id":"ZG8","name":"紫系","hex":"#AB91C0","rgb":[171,145,192]}
        ];

        const PRESETS = {
            "standard": { w: 52, h: 52, title: "标准小板", desc: "尺寸：52×52格（约14cm×14cm），适合钥匙扣、冰箱贴等，新手入门首选" },
            "medium": { w: 78, h: 78, title: "中板", desc: "尺寸：78×78格（约21cm×21cm），适合完整人物、杯垫、摆台等" },
            "large": { w: 104, h: 104, title: "超大板", desc: "尺寸：104×104格（约28cm×28cm），适合装饰挂画、鼠标垫等" },
            "long": { w: 52, h: 104, title: "长方形长条板", desc: "尺寸：52×104格（约14cm×28cm），适合文字横幅、长条立牌、场景横幅等" },
            "mini15": { w: 15, h: 15, title: "迷你小方板", desc: "尺寸：15×15格（约4cm×4cm），巴掌大小，适合耳环、迷你挂件、配件等" },
            "mini20": { w: 20, h: 20, title: "迷你小方板", desc: "尺寸：20×20格（约5cm×5cm），巴掌大小，适合耳环、迷你挂件、配件等" },
            "mini30": { w: 30, h: 30, title: "迷你小方板", desc: "尺寸：30×30格（约8cm×8cm），适合小型挂件、徽章等" },
            "custom": { w: 52, h: 52, title: "自定义尺寸", desc: "自由设置图纸宽高" }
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
            if (preset === "custom") {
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
                    const errorText = await response.text();
                    let errorMsg = "处理失败";
                    try {
                        const error = JSON.parse(errorText);
                        errorMsg = error.error || "处理失败";
                    } catch {
                        errorMsg = errorText || "处理失败";
                    }
                    throw new Error(errorMsg);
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
            const mainCanvas = document.getElementById("mainCanvas");
            const ctx = mainCanvas.getContext("2d");
            
            const legendItems = [];
            document.querySelectorAll('.legend-item').forEach(item => {
                const colorBox = item.querySelector('.legend-color');
                const text = item.querySelector('.legend-text');
                if (colorBox && text) {
                    legendItems.push({
                        color: colorBox.style.backgroundColor,
                        text: text.textContent
                    });
                }
            });

            if (legendItems.length > 0) {
                const legendRowHeight = 30;
                const legendCols = Math.min(Math.ceil(Math.sqrt(legendItems.length)), 6);
                const legendRows = Math.ceil(legendItems.length / legendCols);
                const legendWidth = Math.min(mainCanvas.width, legendCols * 120);
                const legendHeight = legendRows * legendRowHeight + 20;
                
                const exportCanvas = document.createElement('canvas');
                exportCanvas.width = mainCanvas.width;
                exportCanvas.height = mainCanvas.height + legendHeight;
                
                const exportCtx = exportCanvas.getContext('2d');
                
                exportCtx.fillStyle = '#ffffff';
                exportCtx.fillRect(0, 0, exportCanvas.width, exportCanvas.height);
                
                exportCtx.drawImage(mainCanvas, 0, 0);
                
                exportCtx.fillStyle = '#333333';
                exportCtx.font = 'bold 14px Arial';
                exportCtx.textAlign = 'left';
                exportCtx.fillText('色号图例:', 10, mainCanvas.height + 18);
                
                exportCtx.font = '12px Arial';
                legendItems.forEach((item, index) => {
                    const col = index % legendCols;
                    const row = Math.floor(index / legendCols);
                    const x = 10 + col * (legendWidth / legendCols);
                    const y = mainCanvas.height + 35 + row * legendRowHeight;
                    
                    exportCtx.fillStyle = item.color;
                    exportCtx.fillRect(x, y, 20, 20);
                    
                    exportCtx.strokeStyle = '#333';
                    exportCtx.strokeRect(x, y, 20, 20);
                    
                    exportCtx.fillStyle = '#333333';
                    exportCtx.fillText(item.text, x + 25, y + 15);
                });
                
                const link = document.createElement("a");
                link.download = `perler-pattern-${Date.now()}.png`;
                link.href = exportCanvas.toDataURL("image/png");
                link.click();
            } else {
                const link = document.createElement("a");
                link.download = `perler-pattern-${Date.now()}.png`;
                link.href = mainCanvas.toDataURL("image/png");
                link.click();
            }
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
            const presetDesc = document.getElementById("presetDesc");
            presetDesc.innerHTML = `<div class="title">${PRESETS[preset].title}</div><div class="desc">${PRESETS[preset].desc}</div>`;
            
            if (preset === "custom") {
                document.getElementById("customSize").classList.remove("hidden");
            } else {
                document.getElementById("customSize").classList.add("hidden");
            }
            updateCmDisplay();
        });

        document.getElementById("customWidth").addEventListener("input", updateCmDisplay);
        document.getElementById("customHeight").addEventListener("input", updateCmDisplay);

        document.getElementById("generateBtn").addEventListener("click", processImage);
        document.getElementById("downloadBtn").addEventListener("click", downloadPNG);

        document.getElementById("presetDesc").innerHTML = `<div class="title">${PRESETS["standard"].title}</div><div class="desc">${PRESETS["standard"].desc}</div>`;
    </script>
</body>
</html>
"""

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)