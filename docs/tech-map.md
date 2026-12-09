# 3D 워크플로우 자동화: 기술 지도 v0.4

- 작성: 2026-12-08 (KST). v0.3: 평가 기준을 "단계별 최고 성능"으로 전환. v0.4: 궤도 영상→재구성 경로 추가
- 기준 환경: RTX 4090 24GB, Linux, Blender 주력, UE 보조
- 평가 기준: 기술 검증 목적. 상업/비상업·지역 라이선스는 따지지 않음. 단계별 최고 성능 후보를 찾고, 로컬(24GB)과 API를 함께 비교
- 표기: ✅ 근거 있음 / ⚠️ 확인 필요 / 🧪 직접 벤치 필요

## 0. 성능 판단 근거와 한계

- 공개 비교 지표는 사실상 **3D Arena(이미지→3D, 사람 투표 Elo)** 하나가 주력입니다. 2026-11-21 스냅샷 기준 24개 모델, 114,236표.
- 이 지표는 **렌더 이미지의 시각적 선호**라서 토폴로지 품질, UV, PBR 분리, 리깅 적합성은 반영하지 않습니다. 또 최신 모델(Hy3D 3.6, Tripo H3.5, Rodin Gen-2.5, Pixal3D, Direct3D-V3)은 아직 순위에 없거나 표본이 적습니다.
- 결론: 리더보드는 1차 필터로만 쓰고, **우리 파이프라인 기준(형상 → 리토폴 → 리깅까지 살아남는지)의 자체 벤치마크 셋**을 3단계 전에 만들어야 합니다.

3D Arena 상위 (2026-11-21):
| 순위 | 모델 | Elo | 형태 |
|---|---|---|---|
| 1 | PicGen3D | 1415 | API |
| 2 | TRELLIS-3DGS | 1398 | 로컬 (Gaussian, 메시 아님) |
| 3 | Meshy-6 | 1348 | API |
| 5 | Meshy-7 | 1326 (324표, 표본 적음) | API |
| 6 | TRELLIS | 1303 | 로컬 |
| 8 | Hunyuan3D-2 | 1283 | 로컬 |
| 9 | Hunyuan3D-2.1 | 1271 | 로컬 |
| 10 | InstantMesh | 1269 | 로컬 |
| 11 | SAM-3D-Objects-3DGS | 1268 | 로컬 (Gaussian) |
| 18 | TRELLIS.2-4B | 1129 | 로컬 |

TRELLIS.2가 구 TRELLIS보다 낮게 나온 건 의외입니다. 표본 수나 아레나 설정(텍스처 렌더 방식) 영향일 수 있어 🧪 직접 확인 대상입니다.

## 1. 단계별 최고 성능 후보

### 1-1. 입력 준비
| 후보 | 메모 |
|---|---|
| Qwen-Image 2.1 | 컨셉 이미지 생성 (로컬) |
| BiRefNet | 배경 제거 |

### 1-2. 메시 생성 (image → 3D)
**최고 성능 후보 (API):** Hy3D 3.6, Tripo H3.5, Rodin Gen-2.5, Meshy 7.1, PicGen3D
**최고 성능 후보 (로컬 24GB):** Hunyuan3D 2.1, TRELLIS / TRELLIS.2, Pixal3D

| 후보 | 로컬 | 성능 근거 / 메모 |
|---|---|---|
| **Hy3D 3.6** (Tencent, 2026-11-27) | API | 최대 2M face, 2K~8K PBR, 50+ 파트 분리, 쿼드 리토폴·리깅 옵션. 스펙상 현재 가장 완결적인 파이프라인. 아레나 미등재 ⚠️ |
| **Tripo H3.5** (2026-12 초) | API | 얇은 구조·글자 형상 보존, 리토폴·텍스처 개선, 부분 재생성 ⚠️ |
| Rodin Gen-2.5 (2026-05) | API | 스컬프트급 디테일, Quad 모드 ⚠️ |
| Meshy 7 / 7.1 | API | Meshy-6 아레나 3위. 7 계열 API 지오메트리는 12/31 정리 예정이라 버전 고정 주의 |
| PicGen3D | API | 아레나 1위 (1415). 상세 미확인 ⚠️ |
| **Hunyuan3D 2.1** | O (shape+paint, paint ~21GB) | 아레나 로컬 메시 상위권(1271~1283). PBR 페인트 포함, 로컬 완결형 1순위 |
| **TRELLIS / TRELLIS.2-4B** | O (~15GB 가중치) | TRELLIS 1303. TRELLIS.2는 네이티브 PBR, 아레나 점수는 낮음 🧪 |
| **Pixal3D** (Tencent ARC, 2026-05/09) | O (16GB 보고) | 단일/멀티뷰 입력, 자체 정리 단계. 아레나 미등재 🧪 |
| **Direct3D-V3** (2026-11-19) | O (1024 단계 24GB) | refine 전용: 거친 메시 + 레퍼런스 → 고해상 형상. 1536은 24GB 초과 |
| Hi3D v1.0 (2026-10) | O | refine 전용, Sparc3D 기반 |
| TriFlow (ECCV 2026) | O | 아티스트식 저폴리 삼각형 토폴로지. 게임 에셋용으로 흥미로움 🧪 |
| SAM 3D (Meta) | O | 오브젝트/인체, 3DGS 버전 아레나 11위 |
| TripoSG, InstantMesh | O | 비교 기준선 |
| idol (2026-10) | O | 이미지 → Gaussian splat (광고 트랙용) |

조합 가설: 로컬 = Hunyuan3D 2.1 또는 TRELLIS로 형상 → Direct3D-V3로 refine → 리토폴. API 대조군 = Hy3D 3.6 원스톱.

### 1-2b. 대안 경로: 이미지 → 궤도 영상 → 스캔식 재구성 → 리토폴 (사용자 제안, 2026-12-08)

아이디어: 이미지에서 물체를 한 바퀴 도는 영상을 생성하고, 그 프레임을 사진 스캔 데이터처럼 써서 3D를 재구성한 뒤 리토폴로지합니다. 직접 image→3D 모델과 달리 **비디오 모델의 세계 지식과 해상도를 그대로 활용**하고, 각 단계(비디오 모델, 재구성기)를 독립적으로 교체할 수 있어 모델 비종속 원칙에도 잘 맞습니다.

| 단계 | 후보 | 메모 |
|---|---|---|
| ① 궤도 영상 생성 | MiniMax H3 + Orbit LoRA (Plant Orbiter), Wan 2.1/2.2 I2V + orbit LoRA (HumanOrbit 방식), 카메라 컨트롤 LoRA, API 비디오 모델 | 고정 궤도 LoRA면 카메라 포즈를 구성으로 알 수 있어 SfM 생략 가능 |
| ② 카메라·포인트 추정 | VGGT, VGGT-Ω (CVPR 2026), π³, Depth Anything 3, MASt3R, D4RT, VG3R (2026-11), 고전 COLMAP/GLOMAP | 생성 영상은 프레임 간 미세 불일치가 있어 feed-forward 쪽이 강건할 가능성 🧪 |
| ③ 표면 재구성 | 2DGS, PGSR 계열 Gaussian→메시, Poisson + 노멀 기반 미분 렌더링 정제(HumanOrbit 방식), RealityScan(사진측량) | 노멀 추정기(NormalCrafter 등)로 디테일 보강 |
| ④ 리토폴/UV/베이크 | 1-3, 1-4 섹션과 동일 | 고밀도 스캔 메시 → 쿼드 리토폴 → 원본에서 노멀·컬러 베이크 |

선행 사례:
- **Plant Orbiter** (2026-11, [GitHub](https://github.com/zanehartley/plant-orbiter)): 사진 → BiRefNet → MiniMax H3 int8 + Orbit LoRA로 72프레임(5° 간격) 768² 궤도 영상 → splatfacto 3DGS → 2DGS 메시. **RTX 4090 24GB에서 테스트됨**(시스템 RAM 스트리밍, RAM 64GB+ 권장, 가중치 ~67GB). A6000 기준 궤도 약 4분 + 스플랫 약 18분. TRELLIS, TRELLIS.2, Hunyuan3D 2.1, SV3D와 비교표가 레포에 있음 🧪
- **HumanOrbit** (CVPR 2026 Findings): Wan 2.1 I2V 480p에 LoRA → VGGT로 포즈·포인트 → Poisson 초기화 → 마스크·노멀 손실로 미분 렌더링 정제. InstantMesh 등 대비 정성적 우위 주장, 코드 공개 미확인 ⚠️

예상 장단점:
- 장점: 비디오 모델 품질이 오르면 그대로 3D 품질이 오름. 디테일·텍스처 사실감이 직접 image→3D보다 높을 가능성. 광고 트랙(Gaussian 그대로 렌더)과 자산 공유
- 단점: 처리 시간이 김(수십 분 단위). 생성 영상의 뒷면 일관성·프레임 간 형상 흔들림이 재구성 노이즈가 됨. 얇은 구조, 가려진 오목부는 약함
- 검증 포인트: 같은 입력으로 1-2 직접 경로(Hunyuan3D 2.1, TRELLIS, Hy3D 3.6)와 이 경로를 비교. 특히 리토폴 후 형상 보존과 베이크 텍스처 품질

### 1-3. 리토폴로지 / 감면
| 후보 | 메모 |
|---|---|
| Hy3D 3.6 / Tripo / Meshy 내장 쿼드 리토폴 | API 쪽 품질 기준선 |
| Quad Remesher (Exoside, 상용) | 업계 표준급 자동 쿼드. 로컬 최고 성능 후보 🧪 |
| ReQuad (QuadWild bi-MDF) | 오픈소스 중 품질 기대치 가장 높음 🧪 |
| AutoRemesher 1.2.0 (2026-08) | 쿼드 리메셔 |
| TriFlow | 생성 단계에서 저폴리 토폴로지 직접 생성 |
| Blender Decimate | 소품·배경용, UV 유지 |

상세 전략(템플릿 랩핑, 학습형 크로스 필드, 자동 회귀 메시, 에이전트형 엣지 플로우 등)은 [topology-strategies.md](topology-strategies.md) 참고.

현실 인식: 자동 리토폴로지로 **애니메이션용 엣지 플로우를 완성하는 도구는 아직 없습니다.** 캐릭터 관절·얼굴은 후처리가 남습니다.

### 1-4. UV
| 후보 | 메모 |
|---|---|
| xatlas | 헤드리스 자동화 기본값 |
| Blender Smart UV / UVPackmaster(상용) | 패킹 효율 비교 🧪 |
| 연구: PartUV 계열, MV2UV (CVPR 2026) | 코드 공개 여부 ⚠️ |

### 1-5. 텍스처 / PBR
| 후보 | 메모 |
|---|---|
| **Hy3D 3.6** (API) | 8K PBR까지 |
| **Hunyuan3D-Paint 2.1** (로컬, ~21GB) | 로컬 PBR 페인트 1순위 |
| TRELLIS.2 네이티브 PBR | 생성 단계 동시 출력 |
| Meshy N1 (API, 2026-11) | 텍스처 전용 |
| Material Anything, UniTEX, MV2UV, SUPRA-Tex | 연구 계열, 코드 공개 여부 ⚠️ |

### 1-6. 리깅
| 후보 | 메모 |
|---|---|
| **UniRig** (8GB+) | 로컬 1순위. 디폼 본만 생성, 컨트롤 리그 별도 |
| SkinTokens | 휴머노이드 스켈레톤+웨이트 🧪 |
| NVIDIA SOMA-X | 오토 리깅+리타겟 ⚠️ |
| API: Hy3D 3.6 리깅, Meshy(사족 포함), Rodin 프롬프트 리깅 | 대조군 |
| Rigify / Auto-Rig Pro | 컨트롤 리그 레이어 |

### 1-7. 애니메이션
| 후보 | 메모 |
|---|---|
| **HY-Motion 1.0** (Tencent, 2025-12) | 텍스트→모션. Lite 24GB / Full 26GB(4090은 Lite 또는 짧은 클립) |
| Kimodo (NVIDIA) | 상세 미확인 ⚠️ |
| GVHMR 등 영상→모션 | 레퍼런스 영상 모캡 |
| ActionMesh (Meta) | 영상→애니메이션 메시, 32GB+ 필요로 4090 부적합 |
| 리타겟 | SMPL 계열 → 커스텀 리그 (Blender 또는 UE IK Retargeter) |

### 1-8. 렌더 / 영상 (광고 트랙)
| 후보 | 24GB | 메모 |
|---|---|---|
| **Wan 2.2 A14B** | O (FP8+오프로딩) | t2v, i2v 로컬 주력 |
| **HunyuanVideo 1.5** | O (720p) | 1080p 업스케일 패스 |
| **MiniMax H3** | O (INT8) | 텍스트+최대 9장 이미지+3클립+오디오 입력, 스테레오 사운드. 멀티 레퍼런스 강점 |
| Wan-Animate-2 | ⚠️ | 캐릭터 이미지 + 드라이빙 영상 모션 |
| LTX-2.5 | X (최소 32GB) | IC-LoRA 영상 컨디셔닝. 4090에선 오프로딩 실험만 |
| Kandinsky 6.0 Lite | O (~12GB) | 오디오 동기화 |
| 렌더: Blender Cycles/EEVEE, UE MRQ | - | 3D 렌더를 생성형 비디오의 컨트롤 입력으로 |

### 1-9. 오케스트레이션 / 에이전트
| 후보 | 메모 |
|---|---|
| MiniMax M4 (2026-12-03) | 3D 메시 생성기가 아니라 네이티브 멀티모달 LLM. 가중치 "수 주 내 공개 예정". Blender 스크립트 생성·QC 판정 에이전트 후보 |
| **Gemini 4 Neon** | 3D 코딩 벤치·Design Arena 3D 1위권 (2026-11~12). LLM 직접 모델링/3D-to-code 재구성 1순위 후보. 상세는 topology-strategies.md S9 |
| GPT-6.2 Astra, Claude 등 | 비교군. bpy 스크립트 생성, 단계 간 판단, QC |

## 2. 다음 액션 제안

- 3단계 전에 **자체 벤치 셋**(하드서피스 소품, 유기체 캐릭터, 얇은 구조물, 글자 포함 오브젝트 등 10~20장)을 정하고, 로컬 상위 3개와 API 상위 2~3개를 같은 입력으로 돌려 비교합니다.
- 평가 축: 시각 품질, 폴리 수 대비 디테일, 매니폴드/워터타이트, 리토폴 후 형상 보존, PBR 분리 품질, 리깅 성공률, 처리 시간, VRAM.

## 3. 참고: 통합 파이프라인 선행 사례
- [AssetFurnace / image-to-3dlab](https://github.com/Bingeljell/image-to-3dlab): 이미지 → 텍스처·리깅·애니메이션 캐릭터까지 로컬 연결. Pixal3D, TRELLIS.2, Hunyuan3D, SkinTokens, Blender 사용.

## 출처
- https://github.com/zanehartley/plant-orbiter
- https://arxiv.org/html/2602.24148v1 (HumanOrbit)
- https://www.digitalsense.ai/blog/best-of-cvpr-2026
- https://arxiv.org/pdf/2611.28520 (VG3R)
- https://vi3w.in/guides/top-3d-ai-tools-leaderboard (3D Arena 2026-11-21 스냅샷)
- https://app.cinevva.com/guides/ai-3d-model-generation-timeline-2026
- https://app.cinevva.com/guides/frontier-gen-ai-models
- https://github.com/Bingeljell/image-to-3dlab
- https://voyager.so/blog/ai-retopology
- https://vdf.ai/blog/best-local-video-generation-models/
- https://huggingface.co/tencent/HY-Motion-1.0
- https://vi3w.in/guides/unirig-ai-rigging
- https://github.com/mlstr0m/requad
- https://blog.sandbase.ai/minimax-m4-official-launch/
- https://studio.aifilms.ai/blog/direct3d-v3-open-source-native-voxel-3d-mesh-ai
- https://news.sulat.com/2026/12/01/tencent-hy3d/
- https://develop3d.com/ai/tripo-h3-5-ai-updates-3d-asset-fidelity-and-printability
- https://huggingface.co/lihcxr/TriFlow
- https://huggingface.co/facebook/ActionMesh
- https://presenc.ai/research/huggingface-trending-models-november-2026
