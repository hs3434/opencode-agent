# frp 内网穿透配置教程

## 架构

```
外网用户 → [frps 公网:6000] → TLS 加密隧道 → [frpc] → FastAPI:8000
```

---

## 1. 服务端部署（公网服务器 mala2.hs3434.top）

### 1.1 下载并安装

```bash
cd /tmp
wget https://github.com/fatedier/frp/releases/download/v0.61.1/frp_0.61.1_linux_amd64.tar.gz
tar -xzf frp_0.61.1_linux_amd64.tar.gz
cd frp_0.61.1_linux_amd64

sudo cp -f frps frpc /usr/local/bin/
sudo mkdir -p /etc/frp
sudo cp frps.toml /etc/frp/
```

### 1.2 修改配置

```bash
sudo vim /etc/frp/frps.toml
```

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

### 1.3 安装 systemd 服务

```bash
sudo cp /work/opencode-agent/proxy/frps.service /etc/systemd/system/frps.service
sudo systemctl daemon-reload
sudo systemctl enable frps
sudo systemctl start frps
```

### 1.4 防火墙放行

```bash
sudo ufw allow 7000   # frps 控制连接
sudo ufw allow 6000   # 外部访问端口
```

---

## 2. 客户端配置（内网开发机）

### 2.1 下载并安装

```bash
cd /tmp
wget https://github.com/fatedier/frp/releases/download/v0.61.1/frp_0.61.1_linux_amd64.tar.gz
tar -xzf frp_0.61.1_linux_amd64.tar.gz
cd frp_0.61.1_linux_amd64

sudo cp -f frps frpc /usr/local/bin/
sudo mkdir -p /etc/frp
sudo cp frpc.toml /etc/frp/
```

### 2.2 修改配置

```bash
sudo vim /etc/frp/frpc.toml
```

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
name = "fastapi-ws"
type = "tcp"
localIP = "127.0.0.1"
localPort = 8000
remotePort = 6000
```

### 2.3 安装 systemd 服务

```bash
sudo cp /work/opencode-agent/proxy/frpc.service /etc/systemd/system/frpc.service
sudo systemctl daemon-reload
sudo systemctl enable frpc
sudo systemctl start frpc
```

---

## 3. 常用命令

```bash
# 查看状态
sudo systemctl status frps
sudo systemctl status frpc

# 查看日志
sudo journalctl -u frps -f
sudo journalctl -u frpc -f

# 重启服务（修改配置后需要）
sudo systemctl restart frps
sudo systemctl restart frpc

# 重新加载 systemd 配置
sudo systemctl daemon-reload
```

---

## 4. 测试验证

### 4.1 服务端确认 frps 运行

```bash
ps aux | grep frps
tail -f /var/log/frps.log
```

### 4.2 客户端确认 frpc 连接

```bash
tail -f /var/log/frpc.log
# 确认成功日志: [INF] login to server success...
# 确认: [INF] [fastapi-ws] start proxy success
```

### 4.3 外网访问测试

```bash
# 健康检查
curl http://mala2.hs3434.top:6000/health

# WebSocket 连接测试
uv run python - <<'PY'
import asyncio, json, websockets

async def main():
    async with websockets.connect("ws://mala2.hs3434.top:6000/ws/test-user") as ws:
        await ws.send(json.dumps({
            "type": "recommend",
            "request_id": "req-test",
            "profile": {
                "occupation": "测试用户",
                "income_source": "工资",
                "cost_structure": ["房租"],
                "concerns": ["失业"],
                "risk_preference": "保守"
            }
        }))
        async for msg in ws:
            print(json.loads(msg).get("type"))
            break

asyncio.run(main())
PY
```

---

## 5. 文件路径

| 类型 | 路径 |
|------|------|
| 二进制 | `/usr/local/bin/frps`, `/usr/local/bin/frpc` |
| 配置 | `/etc/frp/frps.toml`, `/etc/frp/frpc.toml` |
| systemd | `/etc/systemd/system/frps.service`, `/etc/systemd/system/frpc.service` |
| 日志 | `/var/log/frps.log`, `/var/log/frpc.log` |

---

## 6. 故障排查

| 问题 | 原因 | 解决 |
|------|------|------|
| `login to server fail: authentication failed` | token 不一致 | 检查两端 `auth.token` 是否相同 |
| `connection refused` | 端口未放行 | `sudo ufw allow <port>` |
| frpc 频繁掉线 | 心跳超时 | 调大 `transport.heartbeatTimeout` |
| TLS 错误 | 两端 TLS 设置不一致 | 确保都是 `transport.tls.force = true` / `enable = true` |

---

## 7. 一键安装脚本

也可以直接用 `setup-frp.sh` 脚本（交互式）：

```bash
# 服务端
sudo ./setup-frp.sh server

# 客户端
sudo ./setup-frp.sh client
```
