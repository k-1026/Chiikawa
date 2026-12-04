# 시험: 유튜브 링크 → 동작 시간표 → 마스코트 영상

설계: `docs/superpowers/specs/2026-11-30-marketing-video-link-analysis-design.md`

**생성은 비용이 듭니다.** 생성 요청은 `generate` 에 `--yes-charge` 를 붙였을 때만 보냅니다.
실행 전에 금액을 확인하고 승인을 받으세요.

## 환경변수

| 이름 | 쓰는 명령 |
|---|---|
| `GEMINI_API_KEY` | `analyze` |
| `GEMINI_VIDEO_MODEL` (없으면 `GEMINI_MODEL`) | `analyze` |
| `HF_API_KEY_ID`, `HF_API_KEY_SECRET` | `generate` |

스크립트는 `.env` 파일을 읽지 않습니다. 셸 환경변수로 넣으세요. 키는 대화창이나 커밋에 넣지 않습니다.

## 실행 (저장소 루트에서)

```sh
python3 -m spike.marketing_video.run analyze 'https://youtube.com/shorts/<영상ID>' --run walk01
python3 -m spike.marketing_video.run prompt --run walk01
# 먼저 --yes-charge 없이 실행해 업로드·견적을 확인한다
python3 -m spike.marketing_video.run generate --run walk01 --daekimi <대키미.png> --oejimong <외지몽.png>
# 금액을 확인하고 승인을 받은 뒤에만
python3 -m spike.marketing_video.run generate --run walk01 --daekimi <대키미.png> --oejimong <외지몽.png> --yes-charge
```

- **15초가 넘는 영상은 `analyze` 에 `--clip`(앞 15초 지정)을 붙입니다.**
  `--fps N` 과 `--clip` 은 붙였을 때만 요청에 들어갑니다. 유튜브 링크에서 되는지는 시험 대상입니다.
- `prompt` 는 지시문 글자 수를 보여 줍니다. 지시문 길이 제한은 확인되지 않았고, 스크립트는 전체 지시문을 자르지 않습니다
  (자유 글 항목 하나하나만 300자로 자르고, 빈 항목은 적지 않습니다).
- 생성 길이는 `duration_sec` 와 마지막 구간 끝 시각 중 긴 것을 4~15초로 맞춥니다.
- `--daekimi`, `--oejimong` 은 둘 다 필요하고 파일을 여러 개 줄 수 있습니다. 대키미 파일을 먼저 올리고,
  제출하는 지시문 끝에 몇 번 참고 이미지가 어느 캐릭터인지 적는 문장을 붙입니다 (`prompt.txt` 는 바꾸지 않습니다).
- **먼저 `--yes-charge` 없이 실행하세요.** 이미지를 힉스필드에 올리고 견적까지만 합니다.
  `--yes-charge` 를 붙인 실행은 금액을 본 뒤 멈추지 않고 바로 제출합니다.
  견적이 실패하면 HTTP 상태와 오류 내용을 보여 줍니다. 잘못된 요청은 이 단계에서 확인하세요.
  이 모델의 견적 API 는 확인되지 않아, 정상 요청에도 금액이 안 나올 수 있습니다.

## 같은 동작 글로 이미지 묶음 비교하기

```sh
python3 -m spike.marketing_video.run generate --run walk01b --from walk01 \
  --daekimi <대키미 이미지...> --oejimong <외지몽 이미지...>
```

- `--from` 은 `walk01` 의 `timeline.json`, `prompt.txt` 만 새 `--run` 폴더로 복사합니다. `submit.json` 과 결과는 옮기지 않습니다.
- 새 `--run` 에 같은 이름의 다른 파일이 있으면 덮어쓰지 않고 멈춥니다. 내용이 같으면 그대로 쓰므로,
  같은 명령에 `--yes-charge` 만 붙여 이어 실행할 수 있습니다.
- 캐릭터 고정 규칙을 고친 것은 `prompt.txt` 를 다시 만들기 전에는 반영되지 않습니다.

결과는 `spike/marketing_video/runs/<이름>/` 에 남고 Git 에는 올라가지 않습니다.
`response.json`, `timeline.json`, `prompt.txt`, `submit.json`, `status.json`, `result.mp4`.
`status.json` 은 상태 응답이 올 때마다 바뀌고, 상태가 달라지면 화면에 한 줄 나옵니다.
`status` 항목이 없는 응답이 5번 이어지면 멈춥니다. `status.json` 을 확인하세요. 같은 명령으로 이어서 확인할 수 있습니다.
힉스필드의 결과 주소는 기본 7일 뒤 만료됩니다.

## 이중 과금 방지

`submit.json` 은 제출 전에 `idempotency_key` 와 본문을 먼저 저장합니다.
끊기거나 실패하면 **같은 `--run` 에 `--yes-charge` 를 붙여** 다시 실행하세요.

| `submit.json` 상태 | `--yes-charge` 로 다시 실행하면 |
|---|---|
| `request_id` 있음 | 새로 제출하지 않고 상태를 확인해 결과를 받습니다 (대기 시간 초과·상태 조회 실패·내려받기 실패 뒤에도 같음) |
| `request_id` 없음 | 저장한 키와 본문을 그대로 다시 보냅니다. 업로드를 다시 하지 않고 `--daekimi`, `--oejimong`, `--from`, `prompt.txt` 는 무시합니다 |

- `--yes-charge` 가 없으면 두 경우 모두 아무 요청도 보내지 않습니다.
- `request_id` 가 없는 경우의 재전송은 힉스필드가 같은 `Idempotency-Key` 를 중복으로 처리해 주는 것에 의존합니다.
  키가 얼마 동안 유효한지는 확인하지 않았습니다. 시간이 많이 지났으면 먼저 힉스필드에서 요청 내역을 확인하세요.
- `submit.json` 을 지우거나 새 `--run` 을 만들면 새 생성(새 과금)입니다. 접수된 요청이 없는지 먼저 확인하세요.
- `failed`·`nsfw`·`canceled` 로 끝난 `--run` 은 다시 제출하지 않습니다. 새 `--run` 에 `--from` 으로 분석을 가져올 수 있습니다.
- 제출 응답에서 `request_id` 를 읽지 못하면 받은 응답을 `submit_response.json`(다음부터 `submit_response_2.json` …)에
  남기고 최상위 항목 이름을 보여 줍니다. 접수됐을 수 있으니 확인하세요.
- `request_id` 를 받았는데 `submit.json` 에 저장하지 못하면 화면에 `request_id` 가 나옵니다.
  **그냥 다시 실행하지 말고** 안내대로 `submit.json` 에 먼저 적으세요.
- 제출이 HTTP 400·401·403·422 로 거절되면 그 시도는 접수되지 않은 것으로 안내합니다. `submit.json` 은 그대로 둡니다.
  앞선 시도가 있었던 재전송이면 앞선 결과는 여전히 모릅니다. 422 는 `Idempotency-Key` 를 다른 내용에 다시 쓴 경우일 수도
  있으니 힉스필드에서 요청 내역을 확인하세요.

## 시험

```sh
python3 -m unittest discover -s spike/marketing_video/tests -v
```

외부 서비스를 부르지 않습니다.
