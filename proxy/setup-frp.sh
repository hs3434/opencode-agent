#!/bin/bash
# frp 一键安装脚本（服务端 + 客户端共用）
# 用法:
#   服务端: sudo ./setup-frp.sh server
#   客户端: sudo ./setup-frp.sh client

set -e

FRP_VERSION="0.61.1"
INSTALL_DIR="/etc/frp"
BIN_DIR="/usr/local/bin"

if [ "$ROLE" != "server" ] && [ "$ROLE" != "client" ]; then
    echo "用法: sudo $0 <server|client>"
    echo "  server - 在公网服务器安装 frps"
    echo "  client - 在内网开发机安装 frpc"
    exit 1
fi

echo "==> 下载 frp v${FRP_VERSION}..."
cd /tmp
wget -q "https://github.com/fatedier/frp/releases/download/v${FRP_VERSION}/frp_${FRP_VERSION}_linux_amd64.tar.gz"
tar -xzf "frp_${FRP_VERSION}_linux_amd64.tar.gz"
cd "frp_${FRP_VERSION}_linux_amd64"

echo "==> 安装到 ${INSTALL_DIR}..."
    sudo mkdir -p "${INSTALL_DIR}"
    sudo cp -f frps frpc "${BIN_DIR}/"
    sudo mkdir -p /etc/frp
    sudo cp -f frps.toml frpc.toml /etc/frp/

echo "==> 生成配置..."
if [ "$ROLE" == "server" ]; then
    read -p "请输入认证 token: " TOKEN
    read -p "请输入 frps 监听端口 [7000]: " BIND_PORT
    BIND_PORT="${BIND_PORT:-7000}"
    read -p "请输入对外访问端口 [6000]: " REMOTE_PORT
    REMOTE_PORT="${REMOTE_PORT:-6000}"

    cat > /etc/frp/frps.toml << EOF
bindAddr = "0.0.0.0"
bindPort = ${BIND_PORT}

auth.method = "token"
auth.token = "${TOKEN}"

transport.tls.force = true

log.file = "/var/log/frps.log"
log.level = "info"
log.maxDays = 3
EOF

    echo "==> 复制 systemd 服务文件..."
    sudo cp -f /work/opencode-agent/proxy/frps.service /etc/systemd/system/frps.service

elif [ "$ROLE" == "client" ]; then
    read -p "请输入公网服务器地址 [mala2.hs3434.top]: " SERVER_ADDR
    SERVER_ADDR="${SERVER_ADDR:-mala2.hs3434.top}"
    read -p "请输入 frps 端口 [7000]: " SERVER_PORT
    SERVER_PORT="${SERVER_PORT:-7000}"
    read -p "请输入认证 token: " TOKEN
    read -p "请输入本地 FastAPI 端口 [8000]: " LOCAL_PORT
    LOCAL_PORT="${LOCAL_PORT:-8000}"
    read -p "请输入对外访问端口 [6000]: " REMOTE_PORT
    REMOTE_PORT="${REMOTE_PORT:-6000}"

    cat > /etc/frp/frpc.toml << EOF
serverAddr = "${SERVER_ADDR}"
serverPort = ${SERVER_PORT}

auth.method = "token"
auth.token = "${TOKEN}"

transport.tls.enable = true
transport.heartbeatInterval = 10
transport.heartbeatTimeout = 30

log.file = "/var/log/frpc.log"
log.level = "info"
log.maxDays = 3

[[proxies]]
name = "fastapi-ws"
type = "tcp"
localIP = "127.0.0.1"
localPort = ${LOCAL_PORT}
remotePort = ${REMOTE_PORT}
EOF

    echo "==> 复制 systemd 服务文件..."
    sudo cp -f /work/opencode-agent/proxy/frpc.service /etc/systemd/system/frpc.service
fi

echo "==> 注册 systemd 服务..."
sudo systemctl daemon-reload
sudo systemctl enable "$([ "$ROLE" == "server" ] && echo frps || echo frpc)"
sudo systemctl start "$([ "$ROLE" == "server" ] && echo frps || echo frpc)"

echo ""
echo "==> 安装完成！"
sudo systemctl status "$([ "$ROLE" == "server" ] && echo frps || echo frpc)" --no-pager

echo ""
echo "常用命令:"
echo "  查看状态: sudo systemctl status $([ "$ROLE" == "server" ] && echo frps || echo frpc)"
echo "  查看日志: sudo journalctl -u $([ "$ROLE" == "server" ] && echo frps || echo frpc) -f"
echo "  重启服务: sudo systemctl restart $([ "$ROLE" == "server" ] && echo frps || echo frpc)"
echo "  配置文件: ${INSTALL_DIR}/$([ "$ROLE" == "server" ] && echo frps.toml || echo frpc.toml)"
