---
name: "paddle-ocr"
description: "调用 PaddleOCR Serving 服务进行文字识别。当需要识别图片中的文字、提取文档文本、处理扫描件时调用。支持中英文混排、表格、公式等场景。"
---

# PaddleOCR 文字识别能力

## 定位

调用本地部署的 PaddleOCR Serving 服务（端口 9435），对图片进行光学字符识别（OCR），返回识别到的文本块及置信度。

## 触发条件

- 需要从图片中提取文字信息（截图、扫描件、拍照等）
- 需要识别文档中的中英文混排文本
- 需要处理登机牌、发票、名片、表单等结构化文档
- 其他 Agent 在实现功能时，需要 OCR 能力作为基础组件

## 服务信息

| 项目 | 值 |
|------|-----|
| 服务地址 | `http://localhost:9435` |
| 识别端点 | `POST /ocr` |
| 健康检查 | `GET /health` |
| 部署方式 | PC 本地 Python 进程（paddleocr-env 虚拟环境） |
| 开机自启 | Windows 任务计划程序 `PaddleOCR-Serving`（登录后 30s 启动） |

## 调用方式

### 方式一：传图片 URL

```python
import httpx

r = httpx.post(
    "http://localhost:9435/ocr",
    json={"file": "https://example.com/image.png"},
    timeout=120,
)
data = r.json()
texts = data["result"]["ocrResults"][0]["prunedResult"]["rec_texts"]
scores = data["result"]["ocrResults"][0]["prunedResult"]["rec_scores"]
```

### 方式二：传图片 base64

```python
import httpx, base64

with open("image.png", "rb") as f:
    img_b64 = base64.b64encode(f.read()).decode()

r = httpx.post(
    "http://localhost:9435/ocr",
    json={"file": img_b64},
    timeout=120,
)
```

## 返回数据结构

```json
{
  "logId": "uuid",
  "result": {
    "ocrResults": [
      {
        "prunedResult": {
          "rec_texts": ["文本1", "文本2", ...],
          "rec_scores": [0.99, 0.95, ...],
          "dt_polys": [[[x1,y1],[x2,y2],...], ...],
          "rec_boxes": [[x1,y1,x2,y2], ...]
        }
      }
    ]
  }
}
```

关键字段说明：

| 字段 | 类型 | 说明 |
|------|------|------|
| `rec_texts` | string[] | 识别到的文本列表（按检测顺序排列） |
| `rec_scores` | float[] | 每个文本块的置信度（0~1） |
| `dt_polys` | int[][][] | 文本检测多边形坐标 |
| `rec_boxes` | int[][] | 文本检测矩形框坐标 |

## 使用示例

### 通用 OCR 识别

```python
def ocr_image(image_url_or_path: str) -> list[dict]:
    """识别图片中的文字，返回 [{text, score, box}, ...]"""
    import httpx
    r = httpx.post(
        "http://localhost:9435/ocr",
        json={"file": image_url_or_path},
        timeout=120,
    )
    pr = r.json()["result"]["ocrResults"][0]["prunedResult"]
    return [
        {"text": t, "score": s, "box": b}
        for t, s, b in zip(pr["rec_texts"], pr["rec_scores"], pr["rec_boxes"])
    ]
```

### 提取纯文本

```python
def extract_text(image_url: str) -> str:
    """提取图片中的纯文本内容"""
    import httpx
    r = httpx.post(
        "http://localhost:9435/ocr",
        json={"file": image_url},
        timeout=120,
    )
    pr = r.json()["result"]["ocrResults"][0]["prunedResult"]
    return "\n".join(pr["rec_texts"])
```

## 注意事项

1. **首次启动**：服务首次启动时会自动下载模型（~200MB），耗时约 1-2 分钟
2. **CPU 推理**：当前为 CPU 模式，单张图片推理约 500ms-2s（取决于图片大小）
3. **超时设置**：建议设置 120s 超时，大图片或 PDF 需要更多处理时间
4. **图片格式**：支持 PNG、JPG、JPEG，建议分辨率不低于 300dpi
5. **服务状态**：调用前可通过 `GET /health` 检查服务是否正常运行
6. **不支持 GPU**：当前部署在无 NVIDIA GPU 的环境，如需加速请配置 Docker + CUDA

## 关联

- 服务部署详情见 [handover.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/handover.md) §2026-06-05
- 能力中心架构见 [architecture.md](file:///d:/02%E5%B7%A5%E4%BD%9C/llm/.trae/memory/architecture.md) §能力中心
