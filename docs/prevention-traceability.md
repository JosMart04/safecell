# Prevention evidence and design record

This is an educational exercise with an inert workpiece, a virtual hazard and a simulated permit. A projection cannot establish intent, 3D clearance, contact, injury, a safe stopping distance or correct operating technique. Keep real tools disconnected. Guards, work support, supervision and instruction remain essential.

## Incident evidence

* REF-01. [Massachusetts FACE 03-MA-1NF-01, 2003](https://stacks.cdc.gov/view/cdc/166575), DOI 10.26616/NIOSHSFACE03MA1NF. A 15-year-old in a woodworking class reached around an unguarded blade to retrieve the workpiece and suffered serious finger injuries. The reach, missing protection and work support matter. Our projected approach is a proxy. We do not reconstruct the student's motion.
* REF-02. [OSHA accident 96071.015](https://www.osha.gov/ords/imis/accidentsearch.accident_detail?id=96071.015) describes a workpiece kickback and an involuntary hand movement. A fixed optical mouse can only report surface displacement. A reversal can be deliberate or an artifact.
* REF-03. [OSHA table saw hazards and controls](https://www.osha.gov/etools/woodworking/production/machines-tools/table-saws). Physical protection, training and safe work practices are outside the scope of a vision exercise.

## From observation to falsifiable claim

| Source and hazard | Observable pattern | Requirement and rule | Test and expected evidence | Permitted claim |
|---|---|---|---|---|
| REF-01, HAZ-01 reaching near a hazard | PAT-01 sustained projected reach during a feed pause | REQ-01 require a visible closing track, projected intersection and a recent stable pause after motion | F12 approach, F13 retreat, F14 tangent, F15 common prefix | C1 QNX recognizes a projected reach while the feed sensor is still |
| REF-02, HAZ-02 reversal with continued reach | PAT-02 rapid reversal and projected reach | REQ-02 require recent opposite motion after forward feed plus hand evidence | F16 reversal, F17 reversal alone, F18 missing or stale feed | C2 QNX flags coincident motion in a simulation |
| REF-03, HAZ-03 unreliable observation | PAT-03 loss or disagreement | REQ-03 expire vision independently, abstain on missing context, retain primary ownership | F19 calibration, F20 camera loss or disagreement | C3 the second view never silently takes over |

Implementation map: host/vision/observations.py encodes observations, src/core/sc_prediction.c projects tracked points, src/core/sc_context.c checks time and view agreement, src/qnx/fusion/sc_fusion_main.c runs these rules in the guest. The permit boundary is src/qnx/supervisor/sc_supervisor.c. A projection has lower priority than observed entry and cannot renew a permit. Thresholds are design hypotheses for an inert demo. No source above supplies their numerical values.

## External contribution and evaluation protocol

The team's private research note reviewed public revision 9dc08a2. Its Windows host probe used generated landmarks. All four paths had a 53 px separation at the third observation. Approach and turn shared the same first three observations. In its downsampling exercise 10 of 55 schedules skipped the warning before the observed entry. These are reported fixture results, not independent camera trials. The pilot CSVs are templates. The later repository already includes identity tracking, projection, paired context and supervised IPC.

Freeze parameters before collecting a held-out set. Annotate entry independently on the original video timeline. Compare the same attempts under A (band only, including a wider control), B (hand projection) and C (projection plus mouse). Include pause, turn, parallel travel, occlusion, deliberate reverse, reversed mounting and intervening frames dropped. For each attempt record source, view, configuration, first visible alert, original entry, false alarm, late/missing warning, abstention and recovery. Preserve all attempts in the denominator. Report lead relative to original entry, including negative margins. Do not use the first retained frame after downsampling as ground truth. Equal prefixes must yield equal outputs.

A torso model remains an experiment until it improves held-out lead or coverage at comparable false alarm rates and processing cost. No body posture classifier is claimed.

## Suggested narration

“In a documented school workshop accident, a student reached behind an unguarded blade. We recreated a reach on an inert bench. Watch what happens when the workpiece pauses but the hand keeps moving.”

Show the actual input, projected path, first cause, permit and controller acknowledgment separately. Label generated footage and synthetic inputs. Never promise that this software could have prevented the documented injury.
