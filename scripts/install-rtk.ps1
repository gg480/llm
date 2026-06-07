<#
.SYNOPSIS
    RTK (Rust Token Killer) 配套安装脚本
.DESCRIPTION
    为 LLM-Router 用户提供 RTK 一键安装。
    RTK 是一个 CLI 代理工具，可压缩 Shell 命令输出节省 LLM Token。
    与 LLM-Router 互补使用：RTK 管 Shell 输出、LLM-Router 管 API 路由。
.PARAMETER Force
    强制重新安装（覆盖已有安装）
.PARAMETER ClaudeCode
    安装后自动注入 Claude Code Hook（默认开启）
.EXAMPLE
    .\install-rtk.ps1
    安装 RTK 并注入 Hook
.EXAMPLE
    .\install-rtk.ps1 -Force
    强制重新安装
.LINK
    https://github.com/rtk-ai/rtk
#>

param(
    [switch]$Force,
    [switch]$ClaudeCode = $true
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

Write-Host "=== RTK (Rust Token Killer) 安装脚本 ===" -ForegroundColor Cyan
Write-Host "项目: https://github.com/rtk-ai/rtk" -ForegroundColor Gray
Write-Host ""

# 检测是否已安装
$existingRtk = Get-Command rtk -ErrorAction SilentlyContinue
if ($existingRtk -and -not $Force) {
    Write-Host "RTK 已安装，版本:" -ForegroundColor Yellow
    rtk --version
    Write-Host ""
    Write-Host "如需重新安装，请加上 -Force 参数" -ForegroundColor Yellow
    Write-Host "安装后注入 Hook: rtk init -g" -ForegroundColor Gray
    exit 0
}

# 检查系统代理
$proxy = $env:HTTPS_PROXY -or $env:HTTP_PROXY
if (-not $proxy) {
    Write-Host "⚠ 未检测到系统代理。RTK 安装需要访问 GitHub。" -ForegroundColor Yellow
    Write-Host "  本机推荐代理: http://127.0.0.1:7897" -ForegroundColor Gray
}

# 检测 Rust/Cargo 环境（Windows 推荐用 cargo 安装）
$hasCargo = Get-Command cargo -ErrorAction SilentlyContinue
if ($hasCargo) {
    Write-Host "检测到 Cargo，使用 cargo 安装..." -ForegroundColor Green
    if ($Force) {
        cargo install --git https://github.com/rtk-ai/rtk --force
    } else {
        cargo install --git https://github.com/rtk-ai/rtk
    }
} else {
    Write-Host "未检测到 Cargo，尝试从 GitHub Releases 下载预编译包..." -ForegroundColor Yellow
    Write-Host "推荐安装 Rust 工具链后重试: https://rustup.rs/" -ForegroundColor Gray
    Write-Host ""

    # 下载预编译包
    $repo = "rtk-ai/rtk"
    $releasesUrl = "https://api.github.com/repos/$repo/releases/latest"

    try {
        Write-Host "获取最新版本信息..." -ForegroundColor Gray
        $release = Invoke-RestMethod -Uri $releasesUrl -Headers @{ "Accept" = "application/json" }

        # 检测架构
        $arch = if ([Environment]::Is64BitOperatingSystem) { "x86_64" } else { "i686" }
        $assetName = "rtk-${arch}-pc-windows-msvc.zip"

        $asset = $release.assets | Where-Object { $_.name -eq $assetName }
        if (-not $asset) {
            Write-Host "未找到匹配的 Windows 预编译包: $assetName" -ForegroundColor Red
            Write-Host "请手动安装: https://github.com/rtk-ai/rtk/releases" -ForegroundColor Yellow
            exit 1
        }

        # 下载
        $downloadUrl = $asset.browser_download_url
        $tempZip = Join-Path $env:TEMP "rtk.zip"
        Write-Host "下载 $downloadUrl ..." -ForegroundColor Gray
        Invoke-WebRequest -Uri $downloadUrl -OutFile $tempZip

        # 解压到用户本地 bin
        $installDir = "$env:USERPROFILE\.local\bin"
        if (-not (Test-Path $installDir)) {
            New-Item -ItemType Directory -Path $installDir -Force | Out-Null
        }
        Expand-Archive -Path $tempZip -DestinationPath $installDir -Force

        # 添加到 PATH（如果不在）
        $currentPath = [Environment]::GetEnvironmentVariable("PATH", "User")
        if ($currentPath -notlike "*$installDir*") {
            [Environment]::SetEnvironmentVariable("PATH", "$currentPath;$installDir", "User")
            Write-Host "已将 $installDir 添加到用户 PATH" -ForegroundColor Green
        }

        Remove-Item $tempZip -Force
        Write-Host "RTK 已安装到 $installDir" -ForegroundColor Green
    } catch {
        Write-Host "下载失败: $_" -ForegroundColor Red
        Write-Host "请手动安装:" -ForegroundColor Yellow
        Write-Host "  1. 访问 https://github.com/rtk-ai/rtk/releases" -ForegroundColor Gray
        Write-Host "  2. 下载 rtk-x86_64-pc-windows-msvc.zip" -ForegroundColor Gray
        Write-Host "  3. 解压到 PATH 目录" -ForegroundColor Gray
        exit 1
    }
}

# 验证安装
$rtkPath = Get-Command rtk -ErrorAction SilentlyContinue
if (-not $rtkPath) {
    Write-Host "RTK 安装完成但未在 PATH 中找到，请重启终端后重试" -ForegroundColor Yellow
    exit 0
}

Write-Host ""
Write-Host "RTK 安装成功!" -ForegroundColor Green
$version = & rtk --version 2>$null
Write-Host "  版本: $version" -ForegroundColor Gray
Write-Host "  路径: $($rtkPath.Source)" -ForegroundColor Gray

# 注入 Claude Code Hook
if ($ClaudeCode) {
    Write-Host ""
    Write-Host "注入 Claude Code Hook..." -ForegroundColor Cyan
    try {
        & rtk init -g
        Write-Host "✓ Hook 注入成功！重启 Claude Code 后生效。" -ForegroundColor Green
        Write-Host "  Claude Code 中的所有 Shell 命令输出将自动被 RTK 压缩。" -ForegroundColor Gray
    } catch {
        Write-Host "Hook 注入失败: $_" -ForegroundColor Red
        Write-Host "可手动执行: rtk init -g" -ForegroundColor Yellow
    }
}

# 显示使用提示
Write-Host ""
Write-Host "=== 使用提示 ===" -ForegroundColor Cyan
Write-Host "1. RTK 自动工作：安装 Hook 后无需手动操作" -ForegroundColor Gray
Write-Host "2. 查看节省统计:  rtk gain" -ForegroundColor Gray
Write-Host "3. 查看趋势图表:  rtk gain --graph" -ForegroundColor Gray
Write-Host "4. 发现优化机会:  rtk discover" -ForegroundColor Gray
Write-Host "5. 手动测试命令:  rtk git status" -ForegroundColor Gray
Write-Host ""
Write-Host "RTK + LLM-Router 配合使用效果最佳：" -ForegroundColor Cyan
Write-Host "  RTK         → 压缩 Shell 命令输出（省 ~80% tokens）" -ForegroundColor Gray
Write-Host "  LLM-Router  → 智能路由 API 请求（省 ~30% tokens）" -ForegroundColor Gray
Write-Host "  叠加效果     → 全链路 Token 节省" -ForegroundColor Green
