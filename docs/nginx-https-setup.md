# nginx + frp 内网穿透配置

## 架构

```
外网用户
    ↓ HTTPS :8443
nginx (mala2.hs3434.top)
    ↓ HTTP 明文 :6000
frps (mala2.hs3434.top)
    ↓ TLS 隧道
frpc (本地开发机)
    ↓
FastAPI (:8000)
```

> 现有服务器的 80/443 端口服务不受影响，frp 走额外端口 8443。

---

## 1. nginx 配置（服务器上）

```bash
sudo vim /etc/nginx/sites-available/frp-8443
```

```nginx
server {
    listen 8443 ssl;
    server_name mala2.hs3434.top;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:50m;
    ssl_protocols TLSv1.2 TLSv1.3;

    # WebSocket 支持
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header X-Real-IP $remote_addr;

    location / {
        proxy_pass http://127.0.0.1:6000;
        proxy_read_timeout 300s;
    }
}
```

```bash
# 启用配置
sudo ln -s /etc/nginx/sites-available/frp-8443 /etc/nginx/sites-enabled/

# 检查并重载
sudo nginx -t
sudo systemctl reload nginx

# 防火墙放行
sudo ufw allow 8443
```

---

## 2. frps.toml（服务器上）

```toml
bindAddr = "0.0.0.0"
bindPort = 7000

auth.method = "token"
auth.token = "your-secret-token-here"

transport.tls.force = true

log.file = "/var/log/frps.log"
log.level = "info"
log.maxDays = 3
```

**防火墙放行：**

```bash
sudo ufw allow 7000   # frps 控制连接
sudo ufw allow 6000    # frps TCP 端口
```

---

## 3. frpc.toml（本地开发机）

```toml
serverAddr = "mala2.hs3434.top"
serverPort = 7000

auth.method = "token"
auth.token = "your-secret-token-here"

transport.tls.enable = true
transport.heartbeatInterval = 10
transport.heartbeatTimeout = 30

log.file = "/var/log/frpc.log"
log.level = "info"
log.maxDays = 3

[[proxies]]
name = "fastapi"
type = "tcp"
localIP = "127.0.0.1"
localPort = 8000
remotePort = 6000
```

---

## 4. systemd 服务安装

```bash
# 服务端（服务器）
sudo cp /work/opencode-agent/proxy/frps.service /etc/systemd/system/frps.service
sudo systemctl daemon-reload
sudo systemctl enable frps
sudo systemctl start frps

# 客户端（本地开发机）
sudo cp /work/opencode-agent/proxy/frpc.service /etc/systemd/system/frpc.service
sudo systemctl daemon-reload
sudo systemctl enable frpc
sudo systemctl start frpc
```

---

## 5. 常用命令

```bash
# 查看状态
sudo systemctl status frps
sudo systemctl status frpc

# 查看日志
sudo journalctl -u frps -f
sudo journalctl -u frpc -f

# 重启服务
sudo systemctl restart frps
sudo systemctl restart frpc
```

---

## 6. 访问地址

| 协议 | 地址 |
|------|------|
| HTTPS HTTP | `https://mala2.hs3434.top:8443/health` |
| HTTPS WebSocket | `wss://mala2.hs3434.top:8443/ws/test-user` |

---

## 7. 获取 SSL 证书（Let's Encrypt）

```bash
sudo apt install certbot
sudo certbot --nginx -d mala2.hs3434.top
```

certbot 会自动写入证书路径到 nginx 配置，之后修改 `listen 8443 ssl;` 并添加证书路径即可。

---

## 8. 故障排查

| 问题 | 原因 | 解决 |
|------|------|------|
| `login to server fail: authentication failed` | token 不一致 | 检查两端 `auth.token` 是否相同 |
| `connection refused` | 端口未放行 | `sudo ufw allow <port>` |
| frpc 频繁掉线 | 心跳超时 | 调大 `transport.heartbeatTimeout` |
| nginx 502 | frps 未运行 | 检查 frps 状态 |
