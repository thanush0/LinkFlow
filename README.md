<div align="center">

```text
    __     _       __    ______                
   / /    (_)___  / /__ / ____/____  _      __ 
  / /    / / __ \/ //_// /_   / __ \| | /| / / 
 / /___ / / / / / ,<  / __/  / /_/ /| |/ |/ /  
/_____//_/_/ /_/_/|_|/_/     \____/ |__/|__/   
```

**Streamline Your Cloud File Access**

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://python.org)
[![Docker](https://img.shields.io/badge/Docker-Enabled-blue.svg)](https://docker.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

---

**LinkFlow** is a production-ready Telegram bot that effortlessly bridges cloud file-sharing services with your mobile experience. Seamlessly extract, stream, and download files from platforms like Drive, Mega, and TeraBox directly within Telegram, ensuring fast, secure access on the go.

</div>

---

## 🚀 Key Features

- **Multi-Provider Support**: Google Drive, Dropbox, MEGA, TeraBox, and more.
- **Fast & Secure**: Optimized for speed with file-id caching.
- **Direct Integration**: Watch, download, or grab links without leaving Telegram.
- **Docker-Ready**: Simple deployment via `docker-compose`.
- **Production-Grade**: Includes Nginx reverse proxy, health checks, and rate limiting.

---

## 🛠️ Quick Start

1. **Clone**: `git clone https://github.com/thanush0/LinkFlow.git`
2. **Configure**: `cp .env.example .env` and fill your credentials.
3. **Run**: `docker compose up --build`

---

## 📦 Supported Providers

| Provider | Status |
| :--- | :--- |
| Google Drive | ✅ |
| Dropbox | ✅ |
| MEGA | ✅ |
| TeraBox | ✅ |
| *Many More...* | ... |

---

## ⚖️ Legal Notice

This bot only processes publicly accessible files shared by their owners without authentication or paywalls. It does not bypass any access controls, encryption, or copyright protections.

---

## 📜 License
MIT
