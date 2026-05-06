# Storyboard Generator

스토리 + 캐릭터/제품 사진을 입력하면 일관성을 유지하면서

1. 시네마틱 **샷 분해** (logline → shot list)
2. **이미지 JSON 프롬프트** (카메라/렌즈/조명/구도/색채까지)
3. **Higgsfield Nano Banana 2** 로 캐릭터 reference 기반 이미지 생성
4. **Kling AI 2.1** + **Seedance 2** 영상 프롬프트 (모두 복사 가능한 JSON)

까지 한 번에 만들어주는 앱입니다.

## 구조

```
apps/storyboard/
├── backend/   # FastAPI + LangGraph (Python 3.11+)
│   └── app/
│       ├── graph.py        # breakdown → compose → render
│       ├── nodes/
│       ├── clients/        # Higgsfield Nano Banana 2 client
│       ├── schemas.py
│       ├── prompts.py
│       └── main.py         # FastAPI entrypoint
└── frontend/  # Next.js 15 (App Router) + Tailwind
    ├── app/
    ├── components/
    └── lib/
```

LangGraph로 워크플로우를 구성하기 때문에 노드를 추가/교체해 카메라
스타일·조명 라이브러리·후반 작업 단계 등을 쉽게 확장할 수 있습니다.

## 빠른 시작

### Backend

```bash
cd apps/storyboard/backend
python -m venv .venv && source .venv/bin/activate
pip install -e .

cp .env.example .env
# ANTHROPIC_API_KEY, HIGGSFIELD_API_KEY 입력
# HIGGSFIELD_API_KEY 가 비어 있으면 stub 모드로 동작 (placeholder 이미지)

python -m app.main           # http://localhost:8000
```

### Frontend

```bash
cd apps/storyboard/frontend
cp .env.example .env.local   # BACKEND_URL=http://localhost:8000
npm install
npm run dev                  # http://localhost:3000
```

## 워크플로우

```
        ┌──────────────┐
input──▶│  breakdown   │  Claude Opus 4.7 — 스토리를 logline + 샷 N개로 분해
        └──────┬───────┘
               ▼
        ┌──────────────┐
        │   compose    │  blueprint → ImagePrompt + Kling/Seedance VideoPrompt
        └──────┬───────┘  카메라/렌즈/조명/색팔레트/네거티브 정형화
               ▼
        ┌──────────────┐
        │    render    │  Higgsfield Nano Banana 2 (캐릭터 ref 활용, 병렬)
        └──────┬───────┘
               ▼
            결과 JSON + 이미지 URL
```

## 주요 옵션

| 항목 | 값 |
| --- | --- |
| 포맷 | `cf`, `movie`, `shorts`, `music_video` |
| 화면비 | `1:1`, `4:5`, `9:16`, `16:9`, `2.39:1` |
| 해상도 | `1080p`, `2K`, `4K` (긴 변 기준 1920/2560/3840 px) |
| 샷 개수 | 자동(포맷별 기본값) 또는 1–30 직접 지정 |

## 프롬프트 품질

`app/prompts.py` 의 디렉터 시스템 프롬프트가 모든 샷에 다음을 강제합니다:

- 카메라 바디 (예: ARRI Alexa 35) + 렌즈 (35mm anamorphic T2.0 등)
- 카메라 앵글 / 무브먼트 / 샷 사이즈
- 조명 셋업 + 색온도 + 무드
- 구도 규칙(rule of thirds / symmetry / leading lines …)
- 컬러 팔레트 (hex)
- 분위기 (haze, neon, dust, breath …)
- 스타일 키워드 (cinematic, anamorphic flare, film grain …)
- 네거티브 프롬프트
- 등장 인물·제품의 reference id (Higgsfield 일관성 유지)

샷별로 동일 캐릭터/제품의 visual 디스크립션이 재사용되도록 시스템
프롬프트에 명시되어 있어 캐릭터 룩이 흔들리지 않습니다.

## API

```http
POST /storyboard
Content-Type: application/json

{
  "story": "...",
  "references": [{ "id": "ref_a1", "name": "민지", "role": "character", "image_url": "data:image/png;base64,..." }],
  "aspect_ratio": "2.39:1",
  "resolution": "4K",
  "format_preset": "movie",
  "shot_count": 12,
  "style_notes": "Wong Kar-wai 분위기, 텅스텐 + 네온"
}
```

응답에는 각 샷마다 `image_prompt` (JSON, 복사용), `image_url`,
`kling_prompt` (Kling AI), `seedance_prompt` (Seedance 2) 가 포함됩니다.

```http
POST /uploads        # multipart 이미지 업로드 → CharacterRef 반환
GET  /options        # 선택 가능한 포맷/화면비/해상도
GET  /health
```

## 확장 포인트

- `nodes/breakdown.py` — 다른 LLM(예: Sonnet 4.6)로 교체하거나 룩북
  에이전트를 앞단에 추가
- `nodes/render.py` — Higgsfield 외 다른 이미지 모델로 swap
- `nodes/compose.py` — Kling/Seedance 외 추가 비디오 모델 프롬프트
  (Runway Gen-4, Veo 3 등) 노드 추가
- `prompts.py` — CF / 영화 / 숏츠별 디렉터 프리셋 분기
