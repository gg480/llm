"""PaddleOCR HTTP 服务入口（端口 9435）

提供两个端点：
  - POST /ocr   — 文字识别（支持图片 URL 和 base64）
  - GET  /health — 健康检查

启动方式（在 paddleocr-env 虚拟环境中）：
  python -m backend.services.ocr_server

依赖：
  - paddleocr (paddleocr-env 虚拟环境)
  - fastapi, uvicorn
"""

import base64
import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# ── 日志 ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ocr-server")

# ── PaddleOCR 懒加载 ──
_ocr_instance = None


def get_ocr():
    """获取 PaddleOCR 实例（懒加载，首次调用时自动下载模型）"""
    global _ocr_instance
    if _ocr_instance is None:
        try:
            from paddleocr import PaddleOCR
            logger.info("正在初始化 PaddleOCR（首次加载会下载模型 ~200MB）...")
            _ocr_instance = PaddleOCR(
                use_angle_cls=True,
                lang="ch",
                use_gpu=False,
                show_log=False,
            )
            logger.info("PaddleOCR 初始化完成")
        except ImportError:
            logger.error("paddleocr 未安装，请在 paddleocr-env 虚拟环境中运行")
            raise
        except Exception as e:
            logger.error("PaddleOCR 初始化失败: %s", e)
            raise
    return _ocr_instance


# ── FastAPI 应用 ──

app = FastAPI(title="PaddleOCR Service", version="2.7.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class OCRRequest(BaseModel):
    """OCR 请求

    file: 图片 URL 或 base64 编码的图片数据
    """
    file: str


class OCRResponse(BaseModel):
    logId: str
    result: dict


def _is_url(s: str) -> bool:
    return s.startswith(("http://", "https://", "data:"))


def _decode_base64(s: str) -> bytes:
    """解码 base64 图片数据（支持 data:image/...;base64,... 格式）"""
    if s.startswith("data:"):
        s = s.split(",", 1)[-1]
    return base64.b64decode(s)


def _download_image(url: str, timeout: int = 60) -> bytes:
    """下载远程图片"""
    with httpx.Client(timeout=httpx.Timeout(timeout), follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.content


@app.post("/ocr")
async def ocr(req: OCRRequest):
    """文字识别

    支持两种输入方式：
    1. 图片 URL（http/https）
    2. base64 编码的图片数据（可选 data URI 格式）
    """
    start = time.time()
    log_id = uuid.uuid4().hex[:16]

    try:
        # Step 1: 获取图片数据
        if _is_url(req.file):
            img_data = _download_image(req.file)
            logger.info("已下载图片 (%d bytes, url)", len(img_data))
        else:
            img_data = _decode_base64(req.file)
            logger.info("已解码图片 (%d bytes, base64)", len(img_data))

        # Step 2: 保存临时文件（PaddleOCR 需要文件路径）
        tmp_dir = Path(os.environ.get("TEMP", "/tmp"))
        tmp_path = tmp_dir / f"ocr_{log_id}.png"
        tmp_path.write_bytes(img_data)

        # Step 3: OCR 识别
        ocr_instance = get_ocr()
        result = ocr_instance.ocr(str(tmp_path), cls=True)

        # Step 4: 清理临时文件
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass

        # Step 5: 解析结果
        rec_texts = []
        rec_scores = []
        dt_polys = []
        rec_boxes = []

        if result and result[0]:
            for line in result[0]:
                box = line[0]  # [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
                text_info = line[1]  # (text, score)
                rec_texts.append(text_info[0])
                rec_scores.append(round(float(text_info[1]), 4))
                dt_polys.append([[int(p[0]), int(p[1])] for p in box])
                # 转矩形框 [x_min, y_min, x_max, y_max]
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]
                rec_boxes.append([int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))])

        elapsed = int((time.time() - start) * 1000)
        logger.info("OCR 完成: %d 个文本块, %dms", len(rec_texts), elapsed)

        return OCRResponse(
            logId=log_id,
            result={
                "ocrResults": [
                    {
                        "prunedResult": {
                            "rec_texts": rec_texts,
                            "rec_scores": rec_scores,
                            "dt_polys": dt_polys,
                            "rec_boxes": rec_boxes,
                        }
                    }
                ],
                "elapsed_ms": elapsed,
            },
        )

    except httpx.HTTPStatusError as e:
        logger.warning("下载图片失败: %s", e)
        raise HTTPException(status_code=400, detail=f"图片下载失败: {str(e)}")
    except httpx.TimeoutException:
        raise HTTPException(status_code=408, detail="图片下载超时")
    except base64.binascii.Error as e:
        raise HTTPException(status_code=400, detail=f"Base64 解码失败: {str(e)}")
    except Exception as e:
        logger.exception("OCR 处理异常: %s", e)
        raise HTTPException(status_code=500, detail=f"OCR 识别失败: {str(e)}")


@app.get("/health")
async def health():
    """健康检查"""
    try:
        ocr_instance = get_ocr()
        return {
            "status": "ok",
            "service": "paddle-ocr",
            "version": "2.7.0",
            "model": "ch_PP-OCRv4",
        }
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "service": "paddle-ocr", "error": str(e)},
        )


# ── 直接启动 ──

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("OCR_PORT", "9435"))
    logger.info("启动 PaddleOCR 服务，端口 %d", port)
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
