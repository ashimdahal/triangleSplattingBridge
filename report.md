# Triangle-SplatSim Work Report

Date written: 2026-05-14

This report summarizes the sequential Triangle-SplatSim work completed across the SplatSim and TriangleSplatting+ repositories. It is written as a handoff note so the current state can be reviewed later without re-reading the chat.

## Scope I Followed

The user requested Day 1-8 work, then clarified two important constraints:

- Do the work sequentially. No jumping ahead.
- Do not use fake proxy outputs. Use real assets, real training/export, real geometry, and real PyBullet/contact data where applicable.

The handoff document only defined Days 1 through 6. I completed Days 1-6 and stopped there instead of inventing Day 7/8 scope.

## Repositories Used

SplatSim:

```text
/home/ashim/code/SplatSim
```

TriangleSplatting+:

```text
/home/ashim/code/triangle-splatting2
```

Output data root:

```text
/home/ashim/data/triangle_splatsim
```

Input data root:

```text
/home/ashim/data/splatsim/test_data
```

I used local existing data. For apple, the expected folder `plastic_apple` was not present under `test_data`; the existing local folder was:

```text
/home/ashim/data/splatsim/test_data/sim_plastic_apple
```

I used that local source. I did not download replacement object datasets.

## Branches

I created or switched to these branches:

```text
/home/ashim/code/SplatSim: triangle-splatsim-corl
/home/ashim/code/triangle-splatting2: trianglesplat-corl-integration
```

## Day 1: Real TriangleSplatting+ Asset Training and Export

I trained and exported real TriangleSplatting+ assets for:

- `plastic_apple`
- `plate`
- `plastic_banana`

The runs were short 1000-iteration training runs, not final-quality paper training runs. They were enough to produce real `point_cloud_state_dict.pt` files and real exported triangle PLY meshes.

Generated meshes:

```text
/home/ashim/data/triangle_splatsim/plastic_apple/mesh.ply
/home/ashim/data/triangle_splatsim/plate/mesh.ply
/home/ashim/data/triangle_splatsim/plastic_banana/mesh.ply
```

Important implementation detail:

- TriangleSplatting+ stores `point_cloud_state_dict.pt` under `point_cloud/iteration_1000/`.
- I updated the build helper so it finds the latest real iteration directory and exports from that real state rather than expecting the state file at the model root.
- A copy of the real state is also placed at the model root for convenience.

Validation reports:

```text
/home/ashim/data/triangle_splatsim/plastic_apple/mesh_report.json
/home/ashim/data/triangle_splatsim/plate/mesh_report.json
/home/ashim/data/triangle_splatsim/plastic_banana/mesh_report.json
```

Mesh stats:

```text
plastic_apple:
  vertices: 93871
  faces: 57216
  has colors: true
  surface_area: 2064.315185546875
  watertight: false

plate:
  vertices: 81806
  faces: 4624
  has colors: true
  surface_area: 546.1283569335938
  watertight: false

plastic_banana:
  vertices: 84023
  faces: 5509
  has colors: true
  surface_area: 670.725830078125
  watertight: false
```

## Day 2: TriangleAsset Loader and Debug Preview

I added a real TriangleAsset loading pipeline in SplatSim:

```text
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/assets.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/debug_viz.py
/home/ashim/code/SplatSim/scripts/triangle_inspect_ply.py
/home/ashim/code/SplatSim/scripts/triangle_debug_view.py
```

Capabilities added:

- Load triangle PLYs through Open3D.
- Require real vertices and triangle faces.
- Preserve vertex colors.
- Compute face normals and triangle areas.
- Keep CPU arrays and optional CUDA torch tensors.
- Export meshes back to PLY.
- Generate headless PNG previews.
- Write JSON reports.

Validated API:

```python
TriangleAsset.from_ply(
    name="plastic_apple",
    ply_path="/home/ashim/data/triangle_splatsim/plastic_apple/mesh.ply",
    device="cuda",
)
```

Debug previews generated:

```text
/home/ashim/data/triangle_splatsim/debug/plastic_apple_preview.png
/home/ashim/data/triangle_splatsim/debug/plate_preview.png
/home/ashim/data/triangle_splatsim/debug/plastic_banana_preview.png
```

## Day 3: Alignment to SplatSim Object Coordinates

I added transform utilities and an alignment script:

```text
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/transforms.py
/home/ashim/code/SplatSim/scripts/triangle_align_object.py
```

Implemented:

- Load `objects.yaml` transform matrices.
- Load `objects.yaml` AABBs.
- Build/invert/apply homogeneous transforms.
- Convert PyBullet poses to 4x4 matrices.
- Compare source and target bounds.
- Fit transformed triangle meshes to the SplatSim object AABBs.

Generated aligned meshes:

```text
/home/ashim/data/triangle_splatsim/plastic_apple/aligned_mesh.ply
/home/ashim/data/triangle_splatsim/plate/aligned_mesh.ply
/home/ashim/data/triangle_splatsim/plastic_banana/aligned_mesh.ply
```

Generated alignment reports:

```text
/home/ashim/data/triangle_splatsim/plastic_apple/alignment_report.json
/home/ashim/data/triangle_splatsim/plate/alignment_report.json
/home/ashim/data/triangle_splatsim/plastic_banana/alignment_report.json
```

Important detail:

- I first tried isotropic AABB fitting.
- Apple and banana centers aligned, but plate had a large z-extent mismatch.
- I then added explicit `--fit-mode anisotropic`.
- Final aligned meshes match the configured SplatSim AABBs to floating-point tolerance.

## Day 4: Real Triangle Contact and Replay Features

I added a contact module and replay script:

```text
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/contact.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/logging.py
/home/ashim/code/SplatSim/scripts/triangle_contact_replay.py
```

Contact implementation:

- Uses Open3D `RaycastingScene` for closest point queries when available.
- Has a brute-force point-to-triangle fallback.
- Computes:
  - minimum distance
  - contact boolean
  - nearest triangle id
  - nearest point
  - normal
  - contact patch triangle ids
  - contact patch area
  - signed distance when available
  - penetration proxy

The first version used replay `state`/end-effector points with a spread. After the user clarified “no proxies,” I changed the replay path to reconstruct the PyBullet robot from saved joint states and query real gripper/link positions.

Current real query links:

```text
left_inner_finger_pad
right_inner_finger_pad
dummy_center_indicator_link
```

The script uses replay pickle fields such as:

```text
joint_positions_dummy
all_joint_positions
plastic_apple_position
plastic_apple_orientation
```

I also added real PyBullet object contact labels by loading the matching local object URDF and calling:

- `getContactPoints`
- `getClosestPoints`

Generated real contact logs:

```text
/home/ashim/data/triangle_splatsim/contact_logs/contact_replay.csv
/home/ashim/data/triangle_splatsim/contact_logs/contact_replay.jsonl
/home/ashim/data/triangle_splatsim/contact_logs/apple_contact_replay_traj1.csv
/home/ashim/data/triangle_splatsim/contact_logs/apple_contact_replay_traj1.jsonl
```

Generated policy features:

```text
/home/ashim/data/triangle_splatsim/policy_features/apple_replay_features.csv
/home/ashim/data/triangle_splatsim/policy_features/apple_replay_features_traj1.csv
```

Debug contact visualizations:

```text
/home/ashim/data/triangle_splatsim/debug/contact_replay_apple_100
/home/ashim/data/triangle_splatsim/debug/contact_replay_apple_traj1
```

## Day 5: Rendering-Level Outputs

I added render/comparison utilities:

```text
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/render_bridge.py
/home/ashim/code/SplatSim/scripts/triangle_render_compare.py
```

Generated comparison frames for trajectory `1`, because that trajectory already had saved Gaussian SplatSim RGB frames:

```text
/home/ashim/data/splatsim/bc_data/gello/1/images_1/base_rgb_*.png
```

Generated output folder:

```text
/home/ashim/data/triangle_splatsim/renders/apple_traj1
```

Contents:

```text
10 Gaussian RGB copies
10 triangle mesh render previews
10 contact overlay images
10 side-by-side comparison images
40 PNG files total
```

I also ran native TriangleSplatting+ rendering for the trained apple model:

```bash
python render.py -m /home/ashim/data/triangle_splatsim/plastic_apple --iteration 1000
```

Native TriangleSplatting+ render output:

```text
/home/ashim/data/triangle_splatsim/plastic_apple/train/ours_1000/renders
```

Count:

```text
272 render PNGs
```

Important limitation:

- The replay pickles do not contain camera matrices.
- Therefore, the side-by-side trajectory comparison uses existing Gaussian RGB frames plus real triangle/contact mesh previews, but it is not a fully calibrated same-camera triangle renderer for the SplatSim replay camera.
- The native TriangleSplatting+ render is real, but it renders COLMAP training cameras, not the SplatSim replay camera.

## Day 6: Contact Evaluation and Policy Feature Export

I added and extended:

```text
/home/ashim/code/SplatSim/scripts/eval_triangle_contact.py
```

Generated:

```text
/home/ashim/data/triangle_splatsim/contact_logs/contact_eval.csv
/home/ashim/data/triangle_splatsim/contact_logs/contact_eval_summary.json
```

Evaluation setup:

- Contact CSV: `/home/ashim/data/triangle_splatsim/contact_logs/contact_replay.csv`
- Frames: 80
- Prediction column: triangle contact `contact`
- Ground-truth column: real PyBullet contact label `pybullet_contact`

Results:

```text
triangle_contact_frames: 28
triangle_contact_rate: 0.35
min_distance_min: 2.5917747734638397e-06
min_distance_mean: 0.20557564889740548
min_distance_median: 0.11631238460540771
min_distance_max: 0.6568923592567444

true_positive: 25
false_positive: 3
false_negative: 0
true_negative: 52
precision: 0.8928571428571429
recall: 1.0
f1: 0.9433962264150945
first_contact_frame_offset: -3
```

## SplatSim Files Added

New package:

```text
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/__init__.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/assets.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/contact.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/debug_viz.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/logging.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/render_bridge.py
/home/ashim/code/SplatSim/splatsim/triangle_splatsim/transforms.py
```

New scripts:

```text
/home/ashim/code/SplatSim/scripts/eval_triangle_contact.py
/home/ashim/code/SplatSim/scripts/triangle_align_object.py
/home/ashim/code/SplatSim/scripts/triangle_build_assets.py
/home/ashim/code/SplatSim/scripts/triangle_contact_replay.py
/home/ashim/code/SplatSim/scripts/triangle_debug_view.py
/home/ashim/code/SplatSim/scripts/triangle_inspect_ply.py
/home/ashim/code/SplatSim/scripts/triangle_render_compare.py
```

## TriangleSplatting+ Files Changed

Changed:

```text
/home/ashim/code/triangle-splatting2/train.py
/home/ashim/code/triangle-splatting2/scene/dataset_readers.py
```

What changed:

- `train.py`: LPIPS/VGG metric model initialization is now lazy and only happens when evaluation metrics are actually needed.
- `scene/dataset_readers.py`: Metric3D model loading is lazy and only happens when a normal map is missing. This reduced avoidable GPU memory pressure during preprocessing.

Existing dirty file:

```text
/home/ashim/code/triangle-splatting2/CMakeLists.txt
```

This file was already modified in the handoff state for CUDA 12.4 path handling. I did not redesign that build setup in this pass.

## Validation Commands Run

SplatSim compile validation:

```bash
/home/ashim/miniconda3/envs/splatsim/bin/python -m py_compile \
  scripts/triangle_inspect_ply.py \
  scripts/triangle_debug_view.py \
  scripts/triangle_align_object.py \
  scripts/triangle_build_assets.py \
  scripts/triangle_contact_replay.py \
  scripts/triangle_render_compare.py \
  scripts/eval_triangle_contact.py \
  splatsim/triangle_splatsim/*.py
```

TriangleSplatting+ entry points:

```bash
conda run -n trianglesplat python train.py --help
conda run -n trianglesplat python render.py --help
conda run -n trianglesplat python create_ply.py --help
```

All completed successfully.

## What I Did Not Do

I did not do these items:

- I did not invent Day 7 or Day 8, because the provided handoff only defined Days 1-6.
- I did not run a full 3000/7000/10000-iteration TriangleSplatting+ training job.
- I did not process all 37,241 replay pickle frames.
- I did not run a full RL or behavioral cloning training experiment.
- I did not do real-world robot validation.
- I did not modify the long-running SplatSim robot server loop to permanently integrate Triangle-SplatSim contact into every live observation.
- I did not run the interactive SplatSim launch command at the end, because it opens/holds the PyBullet simulator server.
- I did not generate native TriangleSplatting+ renders for plate or banana; native render was run for apple only.
- I did not produce a fully calibrated same-camera triangle render for the SplatSim replay camera, because the replay pickle files do not include camera matrices.
- I did not use downloaded foreign object datasets.
- I did not fake mesh outputs from Gaussian PLYs.
- I did not replace real PyBullet contact labels with heuristic-only labels in the final evaluation.
- I did not commit changes.
- I did not revert pre-existing dirty worktree changes.

## Known Limitations

The 1000-iteration assets are real, but they are not final-quality assets. Higher iteration counts should improve geometry and render quality.

The aligned meshes use AABB registration against SplatSim object bounds. This makes them usable in the SplatSim object frame, but it is still a coarse registration method. A better final system should use a known calibration transform or object-specific alignment procedure.

The contact query uses real triangle geometry and real PyBullet link states, but only sampled gripper link positions are used. A stronger contact module should sample full gripper collision/link geometry or import the robot link meshes and query mesh-to-mesh proximity.

The render comparison folder demonstrates real Gaussian frames plus real triangle/contact overlays, but not a calibrated triangle camera render for the exact SplatSim replay camera. The missing piece is camera metadata in the replay logs or direct integration into the SplatSim render path.

The PyBullet contact ground truth depends on the local object URDF collision geometry, which may not perfectly match the TriangleSplatting+ surface. This is still real PyBullet contact data, but it is not a perfect physical ground truth for the radiance mesh.

## Main Output Paths

Core assets:

```text
/home/ashim/data/triangle_splatsim/plastic_apple/mesh.ply
/home/ashim/data/triangle_splatsim/plastic_apple/aligned_mesh.ply
/home/ashim/data/triangle_splatsim/plate/mesh.ply
/home/ashim/data/triangle_splatsim/plate/aligned_mesh.ply
/home/ashim/data/triangle_splatsim/plastic_banana/mesh.ply
/home/ashim/data/triangle_splatsim/plastic_banana/aligned_mesh.ply
```

Contact/eval:

```text
/home/ashim/data/triangle_splatsim/contact_logs/contact_replay.csv
/home/ashim/data/triangle_splatsim/contact_logs/contact_eval.csv
/home/ashim/data/triangle_splatsim/contact_logs/contact_eval_summary.json
```

Policy features:

```text
/home/ashim/data/triangle_splatsim/policy_features/apple_replay_features.csv
```

Render outputs:

```text
/home/ashim/data/triangle_splatsim/renders/apple_traj1
/home/ashim/data/triangle_splatsim/plastic_apple/train/ours_1000/renders
```

## Recommended Next Work

The next real steps should be:

1. Train apple, plate, and banana for higher iteration counts.
2. Add camera metadata to replay logs or integrate triangle rendering directly inside the SplatSim render path.
3. Replace point-sampled gripper contact with gripper mesh or collision-shape sampling.
4. Run the contact/eval pipeline over more trajectories.
5. Compare triangle surface contact timing against PyBullet contact across apple, plate, and banana.
6. Add the triangle contact feature vector to policy dataset generation as a maintained experiment path.
