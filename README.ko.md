# cclog

[![English](https://img.shields.io/badge/lang-English-blue.svg)](README.md)
[![한국어](https://img.shields.io/badge/lang-한국어-red.svg)](README.ko.md)

세션별로 어시스턴트의 응답과 thinking 블록을 자동으로 기록하는 Claude Code 플러그인입니다.

## 기능

- **세션별 로그** — 각 Claude Code 세션마다 `.claude/logs/` 아래에 별도의 로그 파일(`{session_id}.log`)이 생성됩니다
- **Thinking & 응답 기록** — `Stop` 이벤트마다 transcript에서 `<thinking>` 블록과 텍스트 응답을 모두 기록합니다
- **`.gitignore` 자동 추가** — 세션 시작 시 `.claude/logs`가 저장소의 `.gitignore`에 없으면 자동으로 추가합니다

## 로그 형식

```
  14:23:01 🧠 THINKING
    Considering the best approach...

  14:23:01 💬 RESPONSE
    Here is the solution...
```

## 설치

[Claude Code](https://docs.anthropic.com/claude-code)와 [uv](https://github.com/astral-sh/uv)가 필요합니다.

Claude Code 안에서 이 저장소를 플러그인 마켓플레이스로 추가한 뒤 플러그인을 설치합니다:

```
/plugin marketplace add limJhyeok/cclog
/plugin install cclog@cclog
```

Claude Code를 재시작하면 hook이 활성화됩니다. 로그는 프로젝트의 `.claude/logs/`에 기록됩니다.

### 로컬 설치 (개발용)

```bash
git clone https://github.com/limJhyeok/cclog
```

```
/plugin marketplace add /path/to/cclog
/plugin install cclog@cclog
```

### 업데이트 / 삭제

```
/plugin marketplace update cclog
/plugin uninstall cclog@cclog
```

## 개발

```bash
# 의존성 설치 (uv 필요)
uv sync --dev

# 테스트 실행
uv run pytest tests/ -v
```
