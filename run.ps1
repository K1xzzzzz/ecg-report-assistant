# 一键启动：安装依赖（首次）并启动 Web 服务，随后打开浏览器
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

if (-not (Test-Path ".venv")) {
    Write-Host "[1/3] 创建虚拟环境 .venv ..."
    python -m venv .venv
}
$py = Join-Path $here ".venv\Scripts\python.exe"
Write-Host "[2/3] 安装依赖 ..."
& $py -m pip install -q -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已生成 .env，如需接入大模型请填入 LLM_API_KEY（不填则运行规则基线模式）"
}

Write-Host "[3/3] 启动服务 http://127.0.0.1:8077"
Start-Process "http://127.0.0.1:8077"
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8077
