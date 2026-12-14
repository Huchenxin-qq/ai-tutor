# 把本地仓库推到 Gitee
# 用法：
#   1. 在 Gitee 新建一个空仓库（不要勾选初始化 README）
#   2. 复制仓库的 HTTPS 地址
#   3. 在本目录执行：
#        powershell -NoProfile -ExecutionPolicy Bypass -File .\push-to-gitee.ps1 -RemoteUrl "https://gitee.com/你的用户名/ai-tutor.git"
#
# 首次推送会要求输入 Gitee 用户名和密码/私人令牌。

param(
    [Parameter(Mandatory = $true)][string]$RemoteUrl,
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"

if (-not (git rev-parse --is-inside-work-tree 2>$null)) {
    throw "当前目录不是 git 仓库"
}

$existing = git remote 2>$null
if ($existing -contains "origin") {
    git remote remove origin
}
git remote add origin $RemoteUrl

Write-Host "remote: $RemoteUrl"
git push -u origin $Branch
Write-Host "完成。去仓库页面确认文件已上传，把仓库链接填进作品介绍文档。"
