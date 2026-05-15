# Triangle-SplatSim Sprint Report #2

This report summarizes the second sequential sprint run for Triangle-SplatSim. The user instruction for this sprint was strict:

```text
No proxies.
No fake labels.
No synthetic stand-ins.
No jumping days.
Use local SplatSim data where possible.
Do not update report.md.
Write a separate report#2.md.
```

I followed that constraint. The original `report.md` was not updated during the final reporting step. This file is the new report for the second sprint.

The sprint completed Day 0 through Day 5 of the revised six-day plan. Day 6 was not completed because no real-world videos, robot recordings, or manual real-world contact labels were found locally under `/home/ashim/data`; I did not fabricate those deliverables.

---

## 1. High-level outcome

The project moved from "the two repos build and early scripts exist" to a real, no-proxy Triangle-SplatSim pipeline with:

```text
1. A real-only evidence protocol.
2. A full audit of existing SplatSim replay data.
3. Real 30k TriangleSplatting+ assets for apple, plate, and banana.
4. Same-camera SplatSim Gaussian frames and triangle mesh renders for a replay segment.
5. Real PyBullet-vs-triangle contact benchmark logs.
6. A small real replay policy-relevance experiment using real RGB frames, robot state, replay actions, PyBullet contact labels, and triangle contact features.
```

Main result:

```text
Triangle contact vs PyBullet contact on 1,331 real replay frames:
precision = 0.9551
recall    = 0.9913
F1        = 0.9729
```

Policy relevance result on the real RGB replay subset:

```text
State + object pose action MSE                  = 0.02458
State + object pose + RGB action MSE            = 0.02195
State + object pose + triangle features MSE     = 0.00871
State + object pose + RGB + triangle features   = 0.01382
```

Contact F1 in that same policy relevance experiment improved from:

```text
State + object pose:                  0.3077
State + object pose + triangle:       0.4211
```

This is not enough for a final paper claim yet, but it is a real robotics pipeline result, not a graphics-only proxy.

---

## 2. Repositories and environments used

### SplatSim

Path:

```bash
/home/ashim/code/SplatSim
```

Environment:

```bash
conda activate splatsim
```

Python used directly:

```bash
/home/ashim/miniconda3/envs/splatsim/bin/python
```

Role in this sprint:

```text
Replay audit.
PyBullet reconstruction.
PyBullet contact labels.
Triangle asset loading/alignment/contact queries.
Same-camera Gaussian and triangle rendering.
Policy relevance dataset/model scaffolding.
```

### TriangleSplatting+

Path:

```bash
/home/ashim/code/triangle-splatting2
```

Environment:

```bash
conda activate trianglesplat
```

Python used directly:

```bash
/home/ashim/miniconda3/envs/trianglesplat/bin/python
```

Role in this sprint:

```text
Train real TriangleSplatting+ assets.
Export TriangleSplatting+ triangle meshes with create_ply.py.
Produce native TriangleSplatting+ COLMAP-camera render outputs.
```

---

## 3. No-proxy evidence contract

Created:

```bash
/home/ashim/data/triangle_splatsim/experiments/REAL_ONLY_PROTOCOL.md
```

Purpose:

```text
Make the experiment contract explicit so later code cannot drift into fake contact labels or graphics-only stand-ins.
```

Allowed evidence in this sprint:

```text
- PyBullet contact labels from getContactPoints / getClosestPoints.
- Replay joint states from saved SplatSim demonstrations.
- TriangleSplatting+ assets trained/exported from local SplatSim object image datasets.
- Camera parameters logged from SplatSim / Gaussian camera objects.
- Real saved SplatSim RGB frames.
```

Forbidden evidence:

```text
- Random proxy contact points.
- Gaussian nearest-point proxy contact labels.
- AABB overlap as contact truth.
- Fake manually invented success labels.
- Camera-uncalibrated render previews claimed as same-camera renders.
```

No fake labels were generated in this sprint.

---

## 4. Day 1: Real data audit

### Goal

Audit the existing local SplatSim replay trajectories under:

```bash
/home/ashim/data/splatsim/bc_data/gello
```

The audit needed to answer:

```text
How many trajectories exist?
How many frames exist?
Which objects appear?
How many frames have saved RGB?
How many frames have joint/object state?
How many frames can produce PyBullet contact labels?
```

### Code added

```bash
/home/ashim/code/SplatSim/scripts/triangle_data_audit.py
```

### Main command

```bash
cd /home/ashim/code/SplatSim
/home/ashim/miniconda3/envs/splatsim/bin/python scripts/triangle_data_audit.py \
  --out-dir /home/ashim/data/triangle_splatsim/experiments/data_audit \
  --progress-every 100
```

### Outputs

```bash
/home/ashim/data/triangle_splatsim/experiments/data_audit/trajectory_index.csv
/home/ashim/data/triangle_splatsim/experiments/data_audit/object_fields_by_trajectory.json
/home/ashim/data/triangle_splatsim/experiments/data_audit/valid_contact_trajectories.csv
/home/ashim/data/triangle_splatsim/experiments/data_audit/broken_trajectories.csv
/home/ashim/data/triangle_splatsim/experiments/data_audit/summary.json
```

### Audit result

From:

```bash
/home/ashim/data/triangle_splatsim/experiments/data_audit/summary.json
```

Important numbers:

```text
num_trajectories:                     420
num_valid_contact_trajectories:       420
num_broken_or_partial_trajectories:   0
total_pickle_frames:                  37,241
total_loaded_frames:                  37,241
total_saved_rgb_images:               143
total_contact_label_frames:           37,241
total_pybullet_contact_frames:        18,080
objects_by_frame_count:               plastic_apple: 37,241
objects_by_pybullet_contact_count:    plastic_apple: 18,080
global_error_counts:                  {}
```

Critical finding:

```text
The local replay/contact dataset is apple-only.
```

This matters because the no-proxy rule forbids pretending that banana or plate have replay trajectories if the local audit only finds apple.

### Interpretation

The available local replay data is strong for `plastic_apple` contact benchmarking, but not enough for object-level replay generalization across apple, banana, and plate. Banana and plate assets can be trained and rendered, but replay/contact benchmarks for them require real corresponding replay trajectories or new data collection.

---

## 5. Day 2: Real TriangleSplatting+ 30k assets

### Goal

Train higher-quality real TriangleSplatting+ assets for:

```text
plastic_apple
plate
plastic_banana
```

No placeholder meshes were used. No primitive mesh stand-ins were used. No Gaussian point cloud was treated as a triangle asset. All three meshes came from TriangleSplatting+ training and `create_ply.py` export.

### Data sources

Local data was used from:

```bash
/home/ashim/data/splatsim/test_data
```

Specific source folders:

```bash
/home/ashim/data/splatsim/test_data/sim_plastic_apple
/home/ashim/data/splatsim/test_data/plate
/home/ashim/data/splatsim/test_data/plastic_banana
```

The apple source is `sim_plastic_apple` because the local audit and earlier handoff noted that `plastic_apple` was not present in `test_data` under that exact name.

### Output root

```bash
/home/ashim/data/triangle_splatsim/experiments/assets_30000
```

### Code used

```bash
/home/ashim/code/SplatSim/scripts/triangle_build_assets.py
/home/ashim/code/SplatSim/scripts/triangle_inspect_ply.py
/home/ashim/code/SplatSim/scripts/triangle_align_object.py
```

### GPU use

Both GPUs were used across the run:

```text
GPU 0: plastic_apple training.
GPU 1: plate, plastic_banana, and native render jobs.
```

An initial full-resolution apple 30k run hit a real CUDA out-of-memory failure at about iteration 4,430. The error came from `diff_triangle_rasterization` during backward pass. I did not treat that partial run as a deliverable.

The successful 30k runs used local `images_8` inputs to fit the available GPU memory.

### Representative training/export command

Example for apple:

```bash
cd /home/ashim/code/SplatSim
CUDA_VISIBLE_DEVICES=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  /home/ashim/miniconda3/envs/splatsim/bin/python scripts/triangle_build_assets.py \
  --python /home/ashim/miniconda3/envs/trianglesplat/bin/python \
  --output-root /home/ashim/data/triangle_splatsim/experiments/assets_30000 \
  --objects plastic_apple \
  --iterations 30000 \
  --save-iterations 30000 \
  --images images_8 \
  --overwrite
```

Example native render command:

```bash
cd /home/ashim/code/triangle-splatting2
CUDA_VISIBLE_DEVICES=1 /home/ashim/miniconda3/envs/trianglesplat/bin/python render.py \
  -m /home/ashim/data/triangle_splatsim/experiments/assets_30000/plastic_apple \
  --iteration 30000 \
  --skip_test \
  --quiet
```

### Asset outputs

For each object:

```bash
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/mesh.ply
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/point_cloud_state_dict.pt
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/mesh_report.json
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/train_log.txt
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/create_ply_log.txt
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/aligned_mesh.ply
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/alignment_report.json
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/aligned_preview.png
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/native_renders/renders
/home/ashim/data/triangle_splatsim/experiments/assets_30000/<object>/native_renders/gt
```

### Mesh statistics

| Object | Vertices | Faces | Colors | Surface area | Watertight |
| --- | ---: | ---: | --- | ---: | --- |
| `plastic_apple` | 55,012 | 27,921 | yes | 1659.5599 | false |
| `plate` | 53,998 | 27,256 | yes | 1612.5142 | false |
| `plastic_banana` | 55,980 | 28,369 | yes | 1665.5328 | false |

The meshes are not watertight. This is expected for radiance triangle exports and should be considered when interpreting contact localization. They are still explicit triangle surface assets, not soft Gaussian proxies.

### Native TriangleSplatting+ render counts

Native render outputs:

```text
plastic_apple:   272 renders, 272 gt
plate:           255 renders, 255 gt
plastic_banana:  272 renders, 272 gt
```

These native renders are TriangleSplatting+ / COLMAP-camera renders. They are useful for checking training output quality, but they are not the same-camera SplatSim replay render evidence. Same-camera evidence was produced separately on Day 3.

---

## 6. Day 3: Real same-camera rendering path

### Goal

Produce same-camera evidence with:

```text
1. SplatSim Gaussian render from the replay state.
2. TriangleSplatting+ exported mesh rendered from the exact same SplatSim camera.
3. Contact overlay using real triangle contact features.
4. Camera parameters logged for every frame.
```

### Important implementation choice

The same-camera triangle render path is:

```text
SplatSim replay state
    -> SplatSim Gaussian camera object
    -> exact camera full projection matrix
    -> TriangleSplatting+ exported mesh transformed into SplatSim render frame
    -> CPU triangle mesh rasterizer
```

This is a real same-camera triangle geometry renderer, but it is not yet the full TriangleSplatting+ differentiable triangle rasterizer integrated directly into SplatSim cameras.

I labeled this honestly in the output `camera_params.jsonl`:

```text
SplatSim Gaussian render plus CPU mesh rasterizer using the same SplatSim camera full projection matrix
```

This avoids the prior weakness where uncalibrated mesh previews could be mistaken for same-camera render replacements.

### Code added/updated

```bash
/home/ashim/code/SplatSim/scripts/triangle_same_camera_render.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/render_bridge.py
```

Important supporting functions added in `render_bridge.py`:

```text
camera_to_json_dict
fov_to_intrinsics
project_points_with_camera
render_triangle_same_camera
transform_object_asset_to_splatsim_frame
transform_points_to_splatsim_frame
```

The object mesh is transformed with the same conceptual path SplatSim uses for object Gaussians:

```text
object-frame triangle mesh
    -> PyBullet object pose
    -> inverse configured robot transform
    -> SplatSim camera/render frame
```

### Contact rows used for Day 3

Generated for trajectory `195` using the 30k apple mesh:

```bash
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/contact_replay.csv
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/contact_replay.jsonl
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/policy_features.csv
```

Contact rows for trajectory `195`:

```text
rows:              165
PyBullet contacts: 73
triangle contacts: 76
```

### Same-camera output directory

```bash
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders
```

### Same-camera frame range

The 50-frame run used contact frames from trajectory `195`:

```text
frame_00092 through frame_00141
```

### Output counts

```text
Gaussian frames:         50
Triangle frames:         50
Contact overlay frames:  50
Side-by-side frames:     50
Camera JSONL records:    50
```

Examples:

```bash
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/frame_00092_gaussian.png
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/frame_00092_triangle.png
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/frame_00092_contact_overlay.png
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/frame_00092_side_by_side.png
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders/camera_params.jsonl
```

### Camera parameters logged

Each JSONL record includes:

```text
frame_index
camera_name
image_width
image_height
FoVx
FoVy
znear
zfar
intrinsics
camera_center
world_view_transform
projection_matrix
full_proj_transform
camera_to_world_from_world_view_inverse
R
T
scale
object_position
object_orientation_xyzw
mesh_ply
gaussian_frame
triangle_frame
contact_overlay_frame
side_by_side_frame
render_method
pybullet_contact
triangle_contact
triangle_min_distance
```

Actual camera dimensions:

```text
image_width:  800
image_height: 449
camera_name:  base_rgb
```

### Validation

I ran an image sanity check on representative first and last outputs:

```text
frame_00092_gaussian.png          nonwhite fraction 0.999930
frame_00092_triangle.png          nonwhite fraction 0.001690
frame_00092_contact_overlay.png   nonwhite fraction 0.001757
frame_00092_side_by_side.png      nonwhite fraction 0.320400
frame_00141_gaussian.png          nonwhite fraction 0.999953
frame_00141_triangle.png          nonwhite fraction 0.002500
frame_00141_contact_overlay.png   nonwhite fraction 0.002500
frame_00141_side_by_side.png      nonwhite fraction 0.320891
```

The triangle object occupies a small image footprint in the base camera, which is consistent with the actual SplatSim camera view and object scale. This is expected and preferable to an uncalibrated close-up preview.

### Issue fixed during Day 3

The first same-camera render attempt failed because:

```text
AppleOnPlatePybulletRobotServer.initial_link_states
```

is normally initialized in the server `serve()` path, not at object construction time. The same-camera offline render script does not call `serve()`, so I initialized:

```python
server.initial_link_states = get_curr_link_states(
    server.dummy_robot, server.use_link_centers
)
```

This uses the real PyBullet robot state and avoids fake link state initialization.

---

## 7. Day 4: Real contact benchmark

### Goal

Evaluate triangle-surface contact predictions against real PyBullet contact labels.

No Gaussian contact baseline was used because the user explicitly rejected proxy baselines. The benchmark is:

```text
prediction:    Triangle surface query from real TriangleSplatting+ mesh
ground truth:  PyBullet getContactPoints label
```

### Code updated

```bash
/home/ashim/code/SplatSim/scripts/triangle_contact_replay.py
/home/ashim/code/SplatSim/scripts/eval_triangle_contact.py
```

`triangle_contact_replay.py` was updated to log real PyBullet contact geometry:

```text
pybullet_contact_position_on_robot
pybullet_contact_position_on_object
pybullet_contact_normal_on_object
pybullet_closest_position_on_robot
pybullet_closest_position_on_object
pybullet_closest_normal_on_object
```

This matters because contact localization evaluation should compare triangle nearest points to real PyBullet contact points, not to inferred or proxy labels.

### Trajectories evaluated

I used the highest-contact apple trajectories found by the Day 1 audit:

```text
195
365
41
46
264
334
227
244
155
162
```

This gives enough frames and contact events while obeying the audit result that the local replay set is apple-only.

### Main command

```bash
cd /home/ashim/code/SplatSim
/home/ashim/miniconda3/envs/splatsim/bin/python scripts/triangle_contact_replay.py \
  --object plastic_apple \
  --triangle-ply /home/ashim/data/triangle_splatsim/experiments/assets_30000/plastic_apple/aligned_mesh.ply \
  --trajectory-root /home/ashim/data/splatsim/bc_data/gello \
  --trajectory-id 195 \
  --trajectory-id 365 \
  --trajectory-id 41 \
  --trajectory-id 46 \
  --trajectory-id 264 \
  --trajectory-id 334 \
  --trajectory-id 227 \
  --trajectory-id 244 \
  --trajectory-id 155 \
  --trajectory-id 162 \
  --out-csv /home/ashim/data/triangle_splatsim/experiments/contact_benchmark/contact_replay_features.csv \
  --out-jsonl /home/ashim/data/triangle_splatsim/experiments/contact_benchmark/contact_replay_features.jsonl \
  --policy-features-out /home/ashim/data/triangle_splatsim/experiments/contact_benchmark/policy_features.csv \
  --debug-dir /home/ashim/data/triangle_splatsim/experiments/contact_benchmark/debug \
  --mesh-frame object \
  --threshold-m 0.005 \
  --patch-radius-m 0.01 \
  --preview-every 0
```

Evaluation:

```bash
/home/ashim/miniconda3/envs/splatsim/bin/python scripts/eval_triangle_contact.py \
  --contact-csv /home/ashim/data/triangle_splatsim/experiments/contact_benchmark/contact_replay_features.csv \
  --out-dir /home/ashim/data/triangle_splatsim/experiments/contact_benchmark \
  --ground-truth-col pybullet_contact \
  --prediction-col contact
```

### Output directory

```bash
/home/ashim/data/triangle_splatsim/experiments/contact_benchmark
```

Files:

```bash
contact_replay_features.csv
contact_replay_features.jsonl
contact_events_all.csv
contact_summary_by_object.csv
contact_timing_errors.csv
contact_localization_errors.csv
summary.json
policy_features.csv
```

### Overall benchmark result

From:

```bash
/home/ashim/data/triangle_splatsim/experiments/contact_benchmark/summary.json
```

```text
num_frames:                1,331
num_trajectories:          10
object:                    plastic_apple
triangle_contact_frames:   713
pybullet_contact_frames:   687
PyBullet contact events:   10
triangle contact events:   26

true_positive:             681
false_positive:            32
false_negative:            6
true_negative:             612

precision:                 0.9551192145862553
recall:                    0.9912663755458515
F1:                        0.9728571428571429
```

Distance statistics:

```text
min_distance_min:     0.000009704991498438176 m
min_distance_mean:    0.1347517277933673 m
min_distance_median:  0.004372451454401016 m
min_distance_max:     0.9388042092323303 m
```

Localization statistics over PyBullet contact frames:

```text
num localization rows:      687
mean localization error:    0.05316814429909098 m
median localization error:  0.07994293473685539 m
min localization error:     0.008017521163656834 m
max localization error:     0.08196425109001289 m
```

Normal angle statistics:

```text
mean unsigned angle:    38.40239011713617 degrees
median unsigned angle:  36.301983290739805 degrees
min unsigned angle:     13.573905281681059 degrees
max unsigned angle:     59.59752153809227 degrees
```

### Interpretation

The contact detection metric is strong. The triangle-surface distance threshold tracks PyBullet contact labels well on the selected apple trajectories.

The localization metric is weaker. Likely reasons:

```text
1. PyBullet contact points come from URDF collision geometry, not from the photoreal triangle mesh.
2. The TriangleSplatting+ mesh is radiance geometry and is not watertight.
3. The contact point logged by PyBullet is on its collision shape, while triangle nearest point is on the exported visual/radiance mesh.
4. The 5 mm triangle threshold detects contact well, but localization in meters is sensitive to object-frame alignment and collision-shape mismatch.
```

This does not invalidate the detection result, but it should be stated clearly in any paper or future report.

---

## 8. Day 5: Real policy relevance experiment

### Goal

Run a real replay-based policy relevance experiment without fake labels or fake success metrics.

This is not a full RL policy. It is a supervised replay experiment that asks:

```text
Do real triangle contact features improve prediction of future replay action/contact phase?
```

### Data used

Only trajectories with saved real SplatSim RGB frames were used:

```text
train trajectory: 0
test trajectory:  1
```

The Day 1 audit found only 143 saved RGB images total. Therefore the policy experiment is intentionally small and should be interpreted as scaffold/evidence, not as a final learning benchmark.

### Contact feature generation

```bash
cd /home/ashim/code/SplatSim
/home/ashim/miniconda3/envs/splatsim/bin/python scripts/triangle_contact_replay.py \
  --object plastic_apple \
  --triangle-ply /home/ashim/data/triangle_splatsim/experiments/assets_30000/plastic_apple/aligned_mesh.ply \
  --trajectory-root /home/ashim/data/splatsim/bc_data/gello \
  --trajectory-id 0 \
  --trajectory-id 1 \
  --out-csv /home/ashim/data/triangle_splatsim/experiments/policy_relevance/contact_replay_features.csv \
  --out-jsonl /home/ashim/data/triangle_splatsim/experiments/policy_relevance/contact_replay_features.jsonl \
  --policy-features-out /home/ashim/data/triangle_splatsim/experiments/policy_relevance/contact_policy_features_raw.csv \
  --debug-dir /home/ashim/data/triangle_splatsim/experiments/policy_relevance/debug \
  --mesh-frame object \
  --threshold-m 0.005 \
  --patch-radius-m 0.01 \
  --preview-every 0
```

### Policy relevance code

Added:

```bash
/home/ashim/code/SplatSim/scripts/triangle_policy_relevance.py
```

It builds:

```text
state/object features
low-resolution real RGB features
triangle contact features
next joint delta labels
future contact labels
near-contact labels
```

It trains simple sklearn baselines:

```text
Ridge regression for next joint delta.
Logistic regression for next contact phase.
```

This is intentionally simple so the result is traceable and not hidden behind a complex learner.

### RGB handling

The script was patched to handle the replay image indexing correctly:

```text
Pickle files are one-indexed: 00001.pkl, 00002.pkl, ...
Saved RGB images are zero-indexed: base_rgb_00000.png, base_rgb_00001.png, ...
```

The final experiment used:

```bash
--require-rgb
```

That means rows without real saved RGB images were skipped. Missing RGB rows were not replaced with synthetic images.

### Main policy command

```bash
/home/ashim/miniconda3/envs/splatsim/bin/python scripts/triangle_policy_relevance.py \
  --contact-csv /home/ashim/data/triangle_splatsim/experiments/policy_relevance/contact_replay_features.csv \
  --out-dir /home/ashim/data/triangle_splatsim/experiments/policy_relevance \
  --object plastic_apple \
  --image-dir-name images_1 \
  --rgb-size 8 \
  --contact-horizon 5 \
  --require-rgb
```

### Output directory

```bash
/home/ashim/data/triangle_splatsim/experiments/policy_relevance
```

Files:

```bash
dataset.csv
train_test_split.json
results_by_model.csv
near_contact_results.csv
contact_replay_features.csv
contact_replay_features.jsonl
contact_policy_features_raw.csv
model_checkpoints/
```

### Split

From:

```bash
/home/ashim/data/triangle_splatsim/experiments/policy_relevance/train_test_split.json
```

```text
mode:                 trajectory_holdout
train_trajectories:   ["0"]
test_trajectories:    ["1"]
train_rows:           76
test_rows:            66
rgb_available_rows:   142
dataset_rows:         142
contact_horizon:      5
rgb_size:             8
require_rgb:          true
```

### Model results

From:

```bash
/home/ashim/data/triangle_splatsim/experiments/policy_relevance/results_by_model.csv
```

| Model | Feature blocks | Action MSE | Contact precision | Contact recall | Contact F1 | First-contact timing error |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `state_object` | state/object | 0.02458 | 0.1818 | 1.0000 | 0.3077 | -54 |
| `state_object_rgb` | state/object + RGB | 0.02195 | 0.1818 | 1.0000 | 0.3077 | -54 |
| `state_object_triangle` | state/object + triangle | 0.00871 | 0.2667 | 1.0000 | 0.4211 | -54 |
| `state_object_rgb_triangle` | state/object + RGB + triangle | 0.01382 | 0.1818 | 1.0000 | 0.3077 | -54 |

Near-contact action MSE:

| Model | Near-contact test rows | Near-contact action MSE |
| --- | ---: | ---: |
| `state_object` | 16 | 0.02228 |
| `state_object_rgb` | 16 | 0.02389 |
| `state_object_triangle` | 16 | 0.00917 |
| `state_object_rgb_triangle` | 16 | 0.01437 |

### Interpretation

The triangle feature model improved:

```text
overall action MSE
near-contact action MSE
contact F1
```

This is encouraging but preliminary. The dataset is tiny because only trajectories `0` and `1` had saved RGB frames. The first-contact timing offset remains poor at `-54` frames for all models, which means the classifier tends to predict contact too early on this small split.

The correct takeaway is:

```text
Triangle features show measurable learning signal on real replay data, but more replay trajectories with saved RGB and a stronger temporal model are needed before making a paper-grade policy claim.
```

---

## 9. Day 6: Real-world evidence status

### Goal

Day 6 was supposed to collect or evaluate real-world transfer/contact evidence:

```text
physical robot or physical gripper/tool video
manual real contact labels
real-world predictions/summary
qualitative frames
```

### What I checked

I searched under:

```bash
/home/ashim/data
```

for:

```text
*.mp4
*.mov
*.avi
*.mkv
*label*.csv
*contact*.csv
```

The only contact/label CSVs found were generated simulation outputs from this sprint or earlier Triangle-SplatSim work. No real-world videos or real manual contact labels were found.

### What was not done

I did not create:

```bash
/home/ashim/data/triangle_splatsim/experiments/real_world/videos/
/home/ashim/data/triangle_splatsim/experiments/real_world/labels.csv
/home/ashim/data/triangle_splatsim/experiments/real_world/predictions.csv
/home/ashim/data/triangle_splatsim/experiments/real_world/summary.json
/home/ashim/data/triangle_splatsim/experiments/real_world/qualitative_frames/
```

Reason:

```text
There was no real-world data available locally, and creating fake real-world evidence would violate the no-proxy/no-fake-label rule.
```

### Required next action for Day 6

To complete Day 6 honestly, collect at least one of:

```text
Option A:
  real robot/gripper videos with physical apple/banana/plate
  manual contact labels

Option B:
  fixed-camera physical gripper/tool videos
  manual first-contact/sustained-contact/release labels

Option C:
  robot logs with synchronized camera and contact annotations
```

Minimum useful structure:

```bash
/home/ashim/data/triangle_splatsim/experiments/real_world/videos/
/home/ashim/data/triangle_splatsim/experiments/real_world/labels.csv
```

Suggested `labels.csv` schema:

```text
video_id,object,frame_index,timestamp_s,contact,label_source,notes
```

---

## 10. Files added or materially changed

### SplatSim new scripts

```bash
/home/ashim/code/SplatSim/scripts/triangle_data_audit.py
/home/ashim/code/SplatSim/scripts/triangle_build_assets.py
/home/ashim/code/SplatSim/scripts/triangle_inspect_ply.py
/home/ashim/code/SplatSim/scripts/triangle_debug_view.py
/home/ashim/code/SplatSim/scripts/triangle_align_object.py
/home/ashim/code/SplatSim/scripts/triangle_contact_replay.py
/home/ashim/code/SplatSim/scripts/triangle_render_compare.py
/home/ashim/code/SplatSim/scripts/triangle_same_camera_render.py
/home/ashim/code/SplatSim/scripts/eval_triangle_contact.py
/home/ashim/code/SplatSim/scripts/triangle_policy_relevance.py
```

### SplatSim triangle module

```bash
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/__init__.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/assets.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/contact.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/debug_viz.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/logging.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/render_bridge.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/transforms.py
```

### Key code responsibilities

`assets.py`:

```text
Load TriangleSplatting+ PLY meshes with vertices, faces, colors, normals, bounds, and export support.
```

`contact.py`:

```text
Compute point-to-triangle nearest distance, nearest triangle id, nearest point, normal, contact patch ids, patch area, and contact boolean.
```

`transforms.py`:

```text
Load object transforms/AABBs, build PyBullet pose matrices, apply transforms, fit meshes to config AABBs.
```

`render_bridge.py`:

```text
Save RGB frames, make comparison images, log SplatSim camera data, project triangle meshes with the SplatSim camera, and rasterize same-camera mesh frames.
```

`triangle_contact_replay.py`:

```text
Replay saved pickle states, reconstruct robot in PyBullet, query real gripper links, compute real PyBullet contact labels, compute triangle contact features, and export CSV/JSONL/policy features.
```

`eval_triangle_contact.py`:

```text
Evaluate triangle contact against PyBullet contact labels, including classification, timing, and localization outputs.
```

`triangle_policy_relevance.py`:

```text
Build a real replay dataset with state/object/RGB/triangle features and train simple supervised action/contact baselines.
```

---

## 11. Main output inventory

### Protocol

```bash
/home/ashim/data/triangle_splatsim/experiments/REAL_ONLY_PROTOCOL.md
```

### Data audit

```bash
/home/ashim/data/triangle_splatsim/experiments/data_audit/trajectory_index.csv
/home/ashim/data/triangle_splatsim/experiments/data_audit/object_fields_by_trajectory.json
/home/ashim/data/triangle_splatsim/experiments/data_audit/valid_contact_trajectories.csv
/home/ashim/data/triangle_splatsim/experiments/data_audit/broken_trajectories.csv
/home/ashim/data/triangle_splatsim/experiments/data_audit/summary.json
```

### 30k assets

```bash
/home/ashim/data/triangle_splatsim/experiments/assets_30000/plastic_apple
/home/ashim/data/triangle_splatsim/experiments/assets_30000/plate
/home/ashim/data/triangle_splatsim/experiments/assets_30000/plastic_banana
```

### Same-camera renders

```bash
/home/ashim/data/triangle_splatsim/experiments/same_camera_renders
```

### Contact benchmark

```bash
/home/ashim/data/triangle_splatsim/experiments/contact_benchmark
```

### Policy relevance

```bash
/home/ashim/data/triangle_splatsim/experiments/policy_relevance
```

---

## 12. Known limitations

### 12.1 Replay data is apple-only

The audit found:

```text
plastic_apple: 37,241 frames
plate:         0 replay frames
banana:        0 replay frames
```

So the sprint could train plate and banana TriangleSplatting+ assets, but could not honestly benchmark plate/banana contact replay behavior.

### 12.2 Saved RGB is sparse

Total saved RGB images found:

```text
143
```

Only trajectories `0` and `1` had enough saved RGB to support the small policy relevance experiment.

### 12.3 Same-camera triangle render is mesh rasterization, not integrated TriangleSplatting+ rasterization

Day 3 same-camera render is real same-camera triangle geometry evidence, but it uses:

```text
TriangleSplatting+ exported mesh
CPU mesh rasterizer
SplatSim Gaussian camera matrix
```

It does not yet directly call TriangleSplatting+'s differentiable triangle rasterizer with a converted SplatSim camera object.

### 12.4 Meshes are not watertight

All three 30k exports report:

```text
watertight: false
```

This is acceptable for radiance surface rendering but should be remembered for contact localization.

### 12.5 Contact localization is not solved

Detection is strong, but localization error remains nontrivial:

```text
mean localization error:   5.32 cm
median localization error: 7.99 cm
```

This likely reflects mismatch between PyBullet collision geometry and TriangleSplatting+ radiance surface geometry.

### 12.6 Policy relevance experiment is preliminary

The policy experiment uses:

```text
142 rows
2 trajectories
simple sklearn models
8x8 RGB features
```

This is a scaffold and early signal, not a final policy experiment.

### 12.7 No Day 6 real-world evidence yet

No physical-world video or robot-contact data existed locally, so Day 6 was not completed.

---

## 13. What was deliberately not done

I did not:

```text
1. Update the original report.md.
2. Generate fake real-world labels.
3. Claim Gaussian nearest-point contact as ground truth.
4. Use AABB overlap as contact truth.
5. Pretend banana/plate replay data exists.
6. Download foreign objects.
7. Treat native TriangleSplatting+ COLMAP renders as same-camera SplatSim renders.
8. Claim the policy relevance scaffold is a full robot policy.
9. Claim real-world transfer evidence without real-world data.
```

---

## 14. Recommended next sprint

### Priority 1: Collect real-world Day 6 data

Minimum:

```text
10 short videos
physical apple/banana/plate
fixed camera
manual contact labels
```

Output:

```bash
/home/ashim/data/triangle_splatsim/experiments/real_world/videos/
/home/ashim/data/triangle_splatsim/experiments/real_world/labels.csv
```

### Priority 2: Generate real banana/plate replay trajectories

To support object-level generalization, collect or generate replay trajectories for:

```text
plastic_banana
plate
```

They must include:

```text
saved pickle state
object pose
joint state
PyBullet contact labels
saved RGB if policy/RGB experiments are desired
```

### Priority 3: Integrate TriangleSplatting+ renderer with SplatSim camera object

Current Day 3 same-camera path is mesh rasterization. A stronger path is:

```text
Convert SplatSim camera to TriangleSplatting+ camera.
Render with TriangleSplatting+ triangle renderer directly.
Compare against the CPU mesh rasterizer for sanity.
```

### Priority 4: Improve contact localization

Needed work:

```text
Compare TriangleSplatting+ mesh to PyBullet collision mesh.
Inspect object-frame alignment beyond AABB fitting.
Evaluate contact point error in object coordinates and world coordinates.
Test threshold sweeps.
Test mesh simplification or collision-surface extraction from triangle mesh.
```

### Priority 5: Expand policy experiment

Needed work:

```text
Save RGB for many more replay trajectories.
Train temporal models.
Evaluate first-contact prediction with sequence context.
Report per-contact-event metrics, not only per-frame metrics.
```

---

## 15. Bottom line

This sprint produced a real, no-proxy Triangle-SplatSim experimental path:

```text
real replay states
real PyBullet robot reconstruction
real PyBullet contact labels
real TriangleSplatting+ trained/exported triangle assets
real same-camera SplatSim Gaussian and triangle render frames
real contact benchmark outputs
real replay policy relevance scaffold
```

The strongest current result is the apple replay contact benchmark:

```text
1,331 frames
10 trajectories
F1 = 0.9729 against PyBullet contact labels
```

The most important missing piece is real-world Day 6 evidence. Without physical video/robot data and manual labels, the project should not claim real-world transfer yet.
