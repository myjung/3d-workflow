# 02. 메시 생성

- 범위: image/text → 3D, 궤도 영상 → 재구성 경로 포함
- 후보 모델과 근거: [tech-map.md](../../docs/tech-map.md) 1-2, 1-2b 절

## 이 폴더에 두는 것

- `experiments/`: 후보별 실험 노트와 재현 스크립트
- `RESULTS.md`: 같은 입력으로 비교한 결과표 (품질, 시간, VRAM)

어댑터 구현 코드는 `src/pipeline3d/adapters/`에 두고, 여기에는 실험과 결과만 둡니다.
