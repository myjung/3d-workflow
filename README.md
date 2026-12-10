# 3d-workflow

텍스트/이미지 입력에서 리깅·애니메이션된 3D 에셋과 렌더까지 이어지는 end-to-end 파이프라인을 관리하는 레포입니다.

- 용도: 게임 에셋, 광고 영상
- 도구: Blender 주력(headless `bpy`), Unreal Engine 보조
- 기준 환경: RTX 4090 24GB, Linux
- 원칙: 특정 모델에 종속되지 않습니다. 각 단계는 어댑터 인터페이스 뒤에 있고 설정 파일에서 교체합니다. 로컬 모델 우선, 비교용으로 API를 씁니다.
- 현재 단계: 기술 검증. 라이선스는 따지지 않고 단계별 최고 성능 후보를 확인합니다.

## 파이프라인 단계

| 단계 | 폴더 | 내용 |
|---|---|---|
| 01 | [stages/01_input](stages/01_input) | 컨셉 이미지, 배경 제거 |
| 02 | [stages/02_mesh_gen](stages/02_mesh_gen) | 메시 생성 (직접 image→3D, 궤도 영상→재구성) |
| 03 | [stages/03_retopo](stages/03_retopo) | 리토폴로지, LOD |
| 04 | [stages/04_uv](stages/04_uv) | UV |
| 05 | [stages/05_texture_lookdev](stages/05_texture_lookdev) | PBR 텍스처, lookdev |
| 06 | [stages/06_rigging](stages/06_rigging) | 리깅 |
| 07 | [stages/07_animation](stages/07_animation) | 애니메이션, 리타겟 |
| 08 | [stages/08_render](stages/08_render) | 렌더, 생성형 비디오 |

## 구조

```
docs/            기술 지도, 토폴로지 전략·데이터 소스, 주간 트렌드(trends/)
stages/          단계별 실험 노트와 비교 결과
src/pipeline3d/  단계 인터페이스, 어댑터 레지스트리, 러너
  adapters/      모델·도구별 어댑터 (로컬, API)
configs/         파이프라인 구성 (단계별로 어떤 어댑터를 쓸지)
bench/           자체 벤치마크 셋 정의와 평가 지표
blender/         headless bpy 스크립트 (임포트, 베이크, QC 렌더)
unreal/          UE 쪽 스크립트 (임포트, 리타겟, MRQ)
```

## 모델 교체 방식

1. `src/pipeline3d/stage.py`의 `Stage`를 구현한 어댑터를 `adapters/`에 추가하고 `@register("단계", "이름")`으로 등록합니다.
2. `configs/*.yaml`에서 단계별 어댑터 이름과 파라미터를 지정합니다.
3. 단계 사이에는 `Artifact`(파일 경로 + 메타데이터)만 오갑니다. 메시 교환 포맷은 glb를 기본으로 합니다.

```
python -m pipeline3d.run configs/pipeline.example.yaml --input concept.png
```

현재는 인터페이스와 러너 뼈대만 있고, 실제 어댑터는 아직 없습니다.

## 문서

- [조사 종합과 로드맵](docs/synthesis-roadmap.md): 단계별 현재 최선, 공백, 검증 과제. 먼저 읽는 문서
- [기술 지도](docs/tech-map.md)
- [토폴로지 전략](docs/topology-strategies.md)
- [프로덕션 토폴로지 수집](docs/topology-sources.md)
- [주간 트렌드](docs/trends/)
