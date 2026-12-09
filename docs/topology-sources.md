# 프로덕션 토폴로지 수집 자동화 방안

- 작성: 2026-12-08 (KST)
- 목적: S1 템플릿 랩핑용 베이스 메시, S8 파인튜닝용 학습 쌍, S9 LLM 모델링용 예시를 **사람이 만든 토폴로지**로 자동 확보
- 기준: 라이선스 무관, 기술 검증 목적 (프로젝트 지침). ✅ 근거 / 💡 제안

## 1. 소스 지도

### 1-1. 캐릭터 템플릿 (S1용, 소수 정예)
| 소스 | 자동화 | 메모 |
|---|---|---|
| **MPFB / MakeHuman** (Blender 애드온) | ◎ Python으로 파라미터 조절 → 무한 생성 | **같은 토폴로지로 체형·성별·나이 변형을 무한히** 만들 수 있고 리그 포함. 휴머노이드 템플릿 1순위 💡 |
| SMPL-X | ◎ | 연구 표준 바디 토폴로지. HY-Motion 등 모션 모델 출력과 직결 → 리타겟 생략 가능 💡 |
| MetaHuman (UE) | ○ UE Python으로 내보내기 | 얼굴 토폴로지·블렌드셰이프 품질 최상급. UE 보조 사용과 연결 |
| Reallusion CC 베이스, Mixamo 캐릭터 | △ 계정 기반 수동/반자동 | 게임용 리그 포함 |
| Blender Studio 베이스 메시, OpenGameArt 베이스 메시 | ○ 스크래핑 | 스타일라이즈드 캐릭터 |

### 1-2. 범용 아티스트 메시 (S8 학습·검색용, 대량)
| 소스 | 규모 | 자동화 | 메모 |
|---|---|---|---|
| **Objaverse 1.0 / XL** | 80만 / 1천만+ | ◎ 공식 Python API (`objaverse` 패키지), Sketchfab 메타데이터 포함 | 토폴로지 품질 편차가 매우 큼 → 필터가 핵심 |
| ShapeNetV2, 3D-FUTURE, ABO, Toys4K | 수만~ | ◎ 다운로드 스크립트 | 가구·제품 위주 |
| Sketchfab Data API + Download API | 수백만 | ○ OAuth 토큰으로 `GET /v3/models/{uid}/download` → glTF ZIP ✅ | 검색 필터(다운로드 가능, 카테고리, 면 수)로 표적 수집 |
| Poly Haven, Kenney, Quaternius | 수천 | ◎ API/일괄 ZIP | 게임용 저폴리 스타일, 깨끗한 토폴로지 비율 높음 |
| Fab (Epic) 무료 에셋 | - | △ | UE 연동 |
| 참고: Mesh-Pro(Tencent, 2026) | 약 130만 쿼드 우세 메시 | - | Objaverse, Objaverse-XL, ShapeNetV2, 3D-FUTURE + 사내 라이선스 에셋을 다단계 필터링해 구축 ✅ → 같은 소스 조합이 검증된 경로라는 근거 |

### 1-3. 코드로 된 메시 (S9용)
| 소스 | 메모 |
|---|---|
| **Sand3D** (2026-11-05) | 106,094개 오브젝트를 각각 Python 프로그램으로 표현. 구성상 쿼드 우세 토폴로지, 10,456개는 관절 포함. 가구·공구·기계 등 하드서피스 위주, 캐릭터·유기체 없음. `pip install sand3d` ✅ → **LLM 모델링 few-shot 예시·파인튜닝 데이터로 바로 사용 가능** |
| Infinigen 등 절차적 생성기 | 파라미터 스윕으로 무한 생성 |

## 2. 자동 수집 파이프라인 (설계안 💡)

```
수집기(소스별 어댑터)
 → 정규화 (Blender headless: 임포트, 정점 병합, 스케일·축 통일, 씬 분리)
 → 토폴로지 복원 (삼각화된 파일은 Tris-to-Quads 후 평면성 검사로 원래 쿼드 복원 가능성 판정)
 → 품질 점수화
 → 분류·주석 (다시점 렌더 → VLM 캡션·카테고리, UniRig 관절, 파트 분할)
 → 중복 제거 (형상 임베딩)
 → 인덱스 DB (렌더 썸네일, 지표, 임베딩, 원본 경로)
```

토폴로지 품질 점수 (자동):
- 쿼드 비율, n-gon 비율, 정점 원자가(valence) 분포, 극점 수
- 엣지 루프 검출: 닫힌 루프 수와 길이, 관절 위치(UniRig) 주변을 감싸는 루프 존재 여부
- 매니폴드, 자기 교차, 면적 균일도, UV 유무
- "AI 생성·스캔 메시" 판별기: 균일 삼각형 밀도, 과도한 면 수 → 제외
- 상위 일부는 사람 샘플 검수로 임계값 보정

## 3. 데이터 증폭 (공격적 제안 💡)

1. **역방향 학습 쌍 자동 생성**: 깨끗한 아티스트 메시를 다시점 렌더 → 그 렌더를 우리 1-2 생성 모델(TRELLIS, Hunyuan3D 등)에 넣어 "AI 메시"를 만듦 → (AI 메시, 원본 토폴로지) 쌍 확보. 실제 파이프라인 입력 분포와 같은 노이즈를 가진 학습 데이터가 됩니다. 값싼 버전은 복셀 리메시 + 노이즈 + 감면으로 열화.
2. **템플릿 변형 무한 생성**: MPFB 파라미터 스윕, SMPL-X 형상 파라미터 샘플링으로 같은 토폴로지의 다양한 체형을 생성 → S1 랩핑 정확도 검증 셋으로도 사용.
3. **코드 프로그램 변형**: Sand3D 프로그램의 파라미터를 바꿔 같은 계열의 하드서피스 변형 대량 생성.
4. **템플릿 자동 선정**: 인덱스 DB에서 형상 임베딩으로 클러스터링 → 클러스터별 토폴로지 점수 최상위를 해당 카테고리 템플릿으로 자동 승격. 새 생성 메시가 들어오면 가장 가까운 템플릿을 검색해 S1에 투입.

## 4. 활용 연결
| 데이터 | 쓰는 곳 |
|---|---|
| 캐릭터 템플릿 (MPFB, SMPL-X, MetaHuman) | S1 템플릿 랩핑, 리그·웨이트 상속 |
| 품질 필터된 범용 메시 + 역방향 쌍 | S2 필드 예측기 / S3 자동 회귀 모델 파인튜닝 (S8) |
| Sand3D 코드 | S9 LLM 모델링 few-shot, 파인튜닝 |
| 인덱스 DB | 템플릿 검색, 벤치 셋 구성 |

## 5. 첫 실행 제안
- 1차: Objaverse 1.0 일부(수천 개) + Poly Haven + MPFB로 수집·점수화 파이프라인을 먼저 돌려, 필터 통과율과 점수 분포를 확인
- 저장 용량: Objaverse-XL 전체는 수 TB급이 될 수 있어 메타데이터 선필터 후 표적 다운로드 💡

## 출처
- https://arxiv.org/html/2603.00526 (Mesh-Pro, 데이터 구성)
- https://sketchfab.com/developers/download-api/downloading-models
- https://objaverse.allenai.org/docs/objaverse-1.0/
- https://huggingface.co/blog/Sandflow/sand3d-106094-3d-objects-in-one-code-substrate-for
- https://studio.blender.org/training/stylized-character-workflow/base-meshes/
- https://docsearch.algolia.com/mcp/docs/repo/makehumancommunity/mpfb2
