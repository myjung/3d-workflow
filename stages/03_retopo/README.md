# 03. 리토폴로지

- 범위: 고밀도 메시 → 게임용 쿼드 토폴로지, LOD
- 후보 모델과 근거: [tech-map.md](../../docs/tech-map.md) 1-3 절

전략 상세는 [topology-strategies.md](../../docs/topology-strategies.md), 학습·템플릿 데이터 수집은 [topology-sources.md](../../docs/topology-sources.md)를 봅니다.

## 이 폴더에 두는 것

- `experiments/`: 후보별 실험 노트와 재현 스크립트
- `RESULTS.md`: 같은 입력으로 비교한 결과표 (품질, 시간, VRAM)

어댑터 구현 코드는 `src/pipeline3d/adapters/`에 두고, 여기에는 실험과 결과만 둡니다.
