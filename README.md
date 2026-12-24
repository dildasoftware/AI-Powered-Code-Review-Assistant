<div align="center">

![CodeReview AI Hero](docs/assets/hero.png)

# 🦉 CodeReview AI
### **The Next Generation Socratic Code Review Platform**
*AI-Powered | Education-Focused | Gamified Learning*

---

[![GitHub License](https://img.shields.io/github/license/dildasoftware/AI-Powered-Code-Review-Assistant?style=for-the-badge)](LICENSE)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://reactjs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

[**Report Bug »**](https://github.com/dildasoftware/AI-Powered-Code-Review-Assistant/issues) · [**Request Feature »**](https://github.com/dildasoftware/AI-Powered-Code-Review-Assistant/issues)

</div>

---

## 🌟 Overview | Genel Bakış

**CodeReview AI** is not just a linter; it's a digital mentor. Designed for computer science students and educators, it uses the **Socratic Method** to guide students through code improvements without simply handing over the answers.

**CodeReview AI**, sadece bir kod tarayıcısı değil, dijital bir mentordur. Bilgisayar bilimleri öğrencileri ve eğitmenleri için tasarlanmış olup, **Sokratik Yöntem**'i kullanarak öğrencilerin doğrudan cevaplara ulaşmak yerine, kodlarını kendilerinin geliştirmesini sağlar.

---

## ✨ Core Features | Temel Özellikler

### 🤖 AI-Driven Mentorship (Socratic Tutor)
Unlike traditional AI tools that "fix" your code, our **Socratic Chat** asks probing questions, providing hints that help the student understand the *why* behind a bug or a pattern.
> *Geleneksel AI araçları kodu sadece "düzeltirken", **Sokratik Sohbet**imiz yol gösterici sorular sorarak öğrencinin hatanın arkasındaki "neden"i anlamasını sağlar.*

### 🔍 4-Layer Hybrid Analysis
We combine deterministic logic with high-level AI reasoning:
1.  **AST Parser**: Structural code validation.
2.  **Pylint/Flake8**: Industry-standard linting.
3.  **Bandit**: Deep security vulnerability scanning.
4.  **AI Insight**: GPT-4o powered reasoning with hallucination control.

### 🎮 Gamified Learning Path
Students earn **XP** and unlock **Badges** (14 unique achievements) as they solve complex problems, keeping engagement levels high through healthy competition and visual progression.

### 👩‍🏫 Teacher Analytics Dashboard
Real-time insights into class performance, common student struggles, and automated assignment tracking for educators.

---

## 🏗️ Architecture | Mimari

```mermaid
graph TD
    A[Frontend: React/TS] -- HTTP/WS --> B[Backend: FastAPI]
    B --> C[AST & Static Analyzers]
    B --> D[AI Reasoning Engine]
    B --> E[Gamification System]
    B --> F[PostgreSQL 16]
    B --> G[Redis & Celery]
    C --> H[Pylint/Bandit/Flake8]
    D --> I[OpenAI GPT-4o-mini]
```

---

## 🚀 Quick Start | Hızlı Başlangıç

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (for local dev)
- Node.js 18+ (for local dev)

### Docker setup (Recommended)
```bash
# Clone the repository
git clone https://github.com/dildasoftware/AI-Powered-Code-Review-Assistant.git
cd AI-Powered-Code-Review-Assistant

# Set environment variables
cp .env.example .env

# Launch the platform
docker-compose up --build
```
Access the frontend at `http://localhost:3000` and backend at `http://localhost:8000`.

---

## 🛠️ Technology Stack | Teknoloji Yığını

-   **Backend**: Python, FastAPI, SQLAlchemy, Redis, Celery, Pydantic, Structlog.
-   **Frontend**: React, TypeScript, Vite, Monaco Editor, Recharts, Tailwind CSS.
-   **Infrastructure**: PostgreSQL, Docker, Nginx.

---

## 🗺️ Roadmap | Yol Haritası

- [x] **v1.0**: Deterministic analysis & Socratic Chat alpha.
- [x] **v1.1**: Gamification engine & UI overlays.
- [x] **v1.2**: Teacher Analytics & Docker containerization.
- [/] **v2.0**: PostgreSQL migration & Multi-language support (In progress).

---

## 📄 License | Lisans

Distributed under the **MIT License**. See `LICENSE` for more information.

---

<div align="center">
Made with ❤️ by Education Enthusiasts
</div>
