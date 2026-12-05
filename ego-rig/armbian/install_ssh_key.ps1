# Chép SSH public key của máy Windows lên TV box (hỏi mật khẩu 1 lần).
# Dùng: & .\install_ssh_key.ps1 [-Target root@192.168.50.40]
param([string]$Target = "root@192.168.50.40")
$pub = Join-Path $env:USERPROFILE ".ssh\id_ed25519.pub"
if (-not (Test-Path $pub)) { ssh-keygen -t ed25519 -N '""' -f ($pub -replace '\.pub$', '') -q }
Get-Content $pub | ssh $Target "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && echo KEY_OK"
