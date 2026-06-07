# LLM-Router Batch Import Trae Local Logs
# Scans Trae local past-chat directories and imports conversations via API
# Maintains a local dedup manifest to avoid re-importing unchanged files

param(
    [switch]$DryRun,
    [string]$ProjectName = "批量导入"
)

$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $PSCommandPath
$ProjectRoot = Resolve-Path "$ScriptDir\.."

# --- Configuration ---

$ApiBase = "http://localhost:9433"
$ImportEndpoint = "$ApiBase/api/v1/import/trae-local"
$DedupManifestDir = Join-Path $env:USERPROFILE ".llm-router"
$DedupManifestFile = Join-Path $DedupManifestDir "imported_logs.json"

$ScanDirs = @(
    [System.IO.Path]::Combine($env:USERPROFILE, ".trae", "past-chats")
    [System.IO.Path]::Combine($env:LOCALAPPDATA, "Trae CN", "workspaceStorage")
    [System.IO.Path]::Combine($env:LOCALAPPDATA, "TRAE SOLO CN", "workspaceStorage")
)

# --- Helper Functions ---

function Write-Status {
    param([string]$Msg, [string]$Color = "Green")
    Write-Host "[$((Get-Date).ToString('HH:mm:ss'))] $Msg" -ForegroundColor $Color
}

function Write-Section {
    param([string]$Title)
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "  $Title" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
}

function Get-ImportedManifest {
    if (Test-Path $DedupManifestFile) {
        try {
            $raw = Get-Content $DedupManifestFile -Raw -Encoding UTF8
            return ($raw | ConvertFrom-Json) -as [hashtable]
        } catch {
            Write-Status "读取已导入清单失败，将重新创建: $($_.Exception.Message)" -Color Yellow
            return @{}
        }
    }
    return @{}
}

function Save-ImportedManifest {
    param([hashtable]$Manifest)
    try {
        New-Item -ItemType Directory -Force -Path $DedupManifestDir | Out-Null
        $json = $Manifest | ConvertTo-Json -Depth 3
        Set-Content -Path $DedupManifestFile -Value $json -Encoding UTF8 -Force
    } catch {
        Write-Status "保存已导入清单失败: $($_.Exception.Message)" -Color Red
    }
}

function Get-FileKey {
    param([string]$FilePath)
    # Normalize path to lowercase for cross-platform consistency
    return $FilePath.ToLower().Replace("\", "/")
}

function Get-FileModTime {
    param([string]$FilePath)
    try {
        $item = Get-Item $FilePath -ErrorAction Stop
        return $item.LastWriteTime.ToString("o")
    } catch {
        return ""
    }
}

function Find-MarkdownFiles {
    $files = @()

    foreach ($dir in $ScanDirs) {
        if (-not (Test-Path $dir)) {
            Write-Status "目录不存在，跳过: $dir" -Color DarkYellow
            continue
        }
        Write-Status "扫描目录: $dir" -Color Gray

        # past-chats 目录下的 .md 文件
        $directMd = Get-ChildItem -Path $dir -Filter "*.md" -File -ErrorAction SilentlyContinue
        foreach ($f in $directMd) {
            $files += $f.FullName
        }

        # workspaceStorage 下的子目录中的 past-chat-*.md 文件
        $pastChats = Get-ChildItem -Path $dir -Filter "past-chat-*.md" -Recurse -File -ErrorAction SilentlyContinue
        foreach ($f in $pastChats) {
            $files += $f.FullName
        }

        # 也扫描子目录中的 *.md（Trae 可能把文件放在子目录里）
        $nestedMd = Get-ChildItem -Path $dir -Filter "*.md" -Recurse -File -ErrorAction SilentlyContinue
        foreach ($f in $nestedMd) {
            if ($files -notcontains $f.FullName) {
                $files += $f.FullName
            }
        }
    }

    # 去重并排序
    return $files | Sort-Object -Unique
}

function Invoke-ImportApi {
    param([string]$FilePath)

    $uri = "$ImportEndpoint`?project_name=$([System.Uri]::EscapeDataString($ProjectName))"

    try {
        $response = Invoke-RestMethod -Uri $uri -Method Post -TimeoutSec 120 -ErrorAction Stop
        if ($response.success) {
            return $response.data
        } else {
            Write-Status "API 返回失败: $($response.error)" -Color Red
            return $null
        }
    } catch {
        Write-Status "API 调用失败: $($_.Exception.Message)" -Color Red
        return $null
    }
}

# --- Main ---

function Main {
    Write-Section "批量导入 Trae 本地对话日志"

    if ($DryRun) {
        Write-Status "DRY RUN 模式：仅列出文件，不实际导入" -Color Yellow
    }

    # 读取已导入清单
    $manifest = Get-ImportedManifest
    Write-Status "已导入清单条目数: $($manifest.Keys.Count)" -Color Gray

    # 扫描文件
    Write-Status "扫描 past-chat 目录..." -Color Cyan
    $allFiles = Find-MarkdownFiles

    if ($allFiles.Count -eq 0) {
        Write-Status "未找到任何 past-chat 文件" -Color Yellow
        Write-Status "扫描的目录:" -Color Gray
        foreach ($dir in $ScanDirs) { Write-Status "  - $dir" -Color Gray }
        Write-Section "统计结果"
        Write-Status "总计: 0 | 新导入: 0 | 已跳过: 0 | 失败: 0" -Color Cyan
        return
    }

    Write-Status "找到 $($allFiles.Count) 个 Markdown 文件" -Color Cyan

    # 分类文件
    $newFiles = @()
    $skippedFiles = @()

    foreach ($f in $allFiles) {
        $key = Get-FileKey -FilePath $f
        $modTime = Get-FileModTime -FilePath $f

        if ($manifest.ContainsKey($key)) {
            $prevModTime = $manifest[$key]
            if ($prevModTime -eq $modTime) {
                $skippedFiles += @{ Path = $f; Reason = "已导入且未修改" }
                continue
            }
        }
        $newFiles += $f
    }

    Write-Status "待导入: $($newFiles.Count) 个 | 已跳过: $($skippedFiles.Count) 个" -Color Cyan

    if ($DryRun) {
        Write-Section "DRY RUN - 文件列表"
        if ($newFiles.Count -gt 0) {
            foreach ($f in $newFiles) {
                $modTime = Get-FileModTime -FilePath $f
                Write-Host "  [待导入] $f" -ForegroundColor Yellow
                Write-Host "          修改时间: $modTime" -ForegroundColor Gray
            }
        }
        if ($skippedFiles.Count -gt 0) {
            foreach ($s in $skippedFiles) {
                Write-Host "  [已跳过] $($s.Path) ($($s.Reason))" -ForegroundColor DarkYellow
            }
        }
        Write-Section "统计结果（DRY RUN）"
        Write-Status "总计: $($allFiles.Count) | 待导入: $($newFiles.Count) | 已跳过: $($skippedFiles.Count)" -Color Cyan
        return
    }

    # 实际导入
    Write-Section "开始导入"
    $imported = 0
    $failed = 0
    $total = $newFiles.Count

    for ($i = 0; $i -lt $total; $i++) {
        $f = $newFiles[$i]
        $modTime = Get-FileModTime -FilePath $f
        $progress = "[$($i+1)/$total]"
        $fileName = Split-Path $f -Leaf

        Write-Status "$progress 正在导入: $fileName" -Color Gray

        $result = Invoke-ImportApi -FilePath $f

        if ($result -ne $null) {
            $imported++
            $key = Get-FileKey -FilePath $f
            $manifest[$key] = $modTime
            $msgCount = if ($result.files) { $result.files.Count } else { $result.imported }
            Write-Status "$progress 导入成功: $fileName (对话数: $msgCount)" -Color Green
        } else {
            $failed++
            Write-Status "$progress 导入失败: $fileName" -Color Red
        }

        # 每导入 5 个文件保存一次清单，避免中途崩溃丢失进度
        if ($imported % 5 -eq 0) {
            Save-ImportedManifest -Manifest $manifest
        }
    }

    # 最终保存清单
    Save-ImportedManifest -Manifest $manifest

    # 输出统计
    Write-Section "统计结果"
    Write-Status "总计: $($allFiles.Count) | 新导入: $imported | 已跳过: $($skippedFiles.Count) | 失败: $failed" -Color Cyan

    if ($failed -gt 0) {
        Write-Status "部分文件导入失败，请检查后端日志" -Color Yellow
    }

    if ($imported -eq 0 -and $failed -eq 0) {
        Write-Status "所有文件均已导入，无需重复导入" -Color Green
    }
}

Main
