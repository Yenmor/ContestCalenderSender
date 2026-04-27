# Contest Calendar

一个用于抓取近期 CTF 和算法竞赛，并同步到 Google Calendar 的 Python 服务。

容器启动后会自动初始化运行目录、默认配置和 SQLite 数据库，并提供 Web UI 配置页面。

第一版内置平台：

- CTFtime
- Codeforces
- AtCoder

## 本地运行

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m contest_calendar once --config config.json
```

默认 `config.json` 里 Google Calendar 是 `dry_run`，会打印将要同步的日历事件，不会真的写入 Google Calendar。

## Google Calendar 配置

1. 在 Google Cloud Console 创建 OAuth Client，类型选择 Desktop app。
2. 下载客户端 JSON，放到：

```text
secrets/google_oauth_client.json
```

3. 修改 `config.json`：

```json
{
  "calendar": {
    "enabled": true,
    "dry_run": false,
    "calendar_id": "primary"
  }
}
```

如果使用命令行，第一次同步前先在本机完成授权：

```bash
python -m contest_calendar auth-google --config config.json
```

授权后 token 会写入 `secrets/google_token.json`。Docker 部署时会把 `secrets/` 挂载进容器，容器会直接使用这个 token。

如果使用 Web UI，可以直接在页面里粘贴 OAuth JSON，然后点击 Google 授权按钮。页面会显示需要配置到 Google OAuth Client 的 Redirect URI。

## Docker 部署

```bash
docker compose up --build -d
```

启动后打开：

```text
http://localhost:8090
```

容器会执行：

```bash
python -m contest_calendar web --config /app/config/config.json --host 0.0.0.0 --port 8080
```

首次启动时，如果 `./config/config.json` 不存在，容器会自动根据 `config.example.json` 创建。默认每 6 小时抓取并同步一次，可在 Web UI 或 `config/config.json` 的 `app.run_interval_minutes` 修改。

Docker 挂载目录：

- `./config`：Web UI 保存的配置
- `./data`：SQLite 数据库
- `./secrets`：Google OAuth JSON 和 token

## Web UI

Web UI 支持：

- 修改基础同步参数
- 修改 Google Calendar 写入参数
- 粘贴保存 Google OAuth client JSON
- 打开 Google 授权流程
- 启用/停用 CTFtime、Codeforces、AtCoder
- 修改每个平台的 URL、limit、tags、options
- 手动触发一次同步
- 查看配置、凭据、token、同步状态

## 增加平台

平台通过 `config.json` 的 `platforms` 配置启用。新增平台时，需要：

1. 在 `contest_calendar/platforms/` 下新增一个 client。
2. 在 `contest_calendar/platforms/__init__.py` 的 `REGISTRY` 注册。
3. 在 `config.json` 增加对应平台配置。

每个平台最终都要返回统一的 `ContestEvent`，这样同步和去重逻辑不用改。
