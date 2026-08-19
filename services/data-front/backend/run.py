"""data-front 开发启动入口（生产用 uvicorn 直启）。"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.main:app", host="0.0.0.0", port=8007, reload=True)
