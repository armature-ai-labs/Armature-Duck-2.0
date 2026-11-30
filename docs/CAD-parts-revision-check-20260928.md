# Verification of main repository structural parts and CAD version (2026-09-28)

**Verification conclusion: Originally not completely aligned.** Print STL, assembly preview and training geometry for the main repository are from the upstream XL330 model; the CAD repository has released Feetech v2.1. Old files cannot be directly used as print exports of the latest Feetech CAD.

**According to the processing method after user confirmation: the model points directly to the supporting CAD repository.** The main repository has been removed `print/` 45 old single pieces of STL,`cad/` The 16 assembly STL and old comparison tables, these two directories were changed to download entrances; the Chinese and English homepage, BOM, purchasing instructions and signature were adjusted simultaneously. Old files can be traced from Git history, and subsequent versions of the model are unified in [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad) Maintenance.

The description of the CAD repository has been revised simultaneously: the XL330 print entry no longer jumps back to the old STL of the main repository, but instead points to the v1.1 source file of the main repository; the version boundary between 09-15 3MF and the old BOM has also been marked. This round only modified the README of the repository, and did not update CAD, 3MF or workbooks.

There is no re-export or rearrangement of CAD/3MF in this round, nor replacement of training, web model and physical parameters. Analysis export script default writes are ignored `analysis-output/cad-upstream/`, to avoid regenerating a set of main repository download files. The inspection evidence before modification is retained below and has been reviewed by an independent agent.

## Check the baseline

| Object | version/result |
|---|---|
| Remote end of main repository `fanhao375/microduck-replica` | `a23f4c18a4741a3cde5257e639960ea37bbadd8d` |
| CAD remote `fanhao375/microduck-replica-cad` | `749fcefb404a0750777d7cc8badfe30700df2f9b` |
| Feetech latest release | [v2.1, 2026-09-25](https://github.com/fanhao375/microduck-replica-cad/releases/tag/v2.1) |
| XL330 latest release | [v1.1, 2026-09-15](https://github.com/fanhao375/microduck-replica-cad/releases/tag/v1.1) |
| Local CAD working directory at start of verification | `1623d34`; Check to use the fetched remote end `749fcefb`. The remote version has been fast forwarded before subsequent corrections to the README. |

Independent review and comparison of main repositorys one by one `print/`, `cad/` A total of 65 Git blobs of files, local and remote from the main repository. Therefore, the following differences are not only not updated locally, but also exist in the main repository online version.

## What is not synchronized

| Content | Check status before modification | Practical impact |
|---|---|---|
| [Print of the old main repository](https://github.com/fanhao375/microduck-replica/tree/a23f4c18a4741a3cde5257e639960ea37bbadd8d/print) | 30 STL walking SHA256s all with local upstream `microduck_rl` The original grid is consistent and consistent with the corresponding grid in the main repository training directory. | It has not been replaced by the modified version of Feetech CAD and cannot be used as the "latest complete set of Feetech prints". |
| [Assembly preview of the old main repository](https://github.com/fanhao375/microduck-replica/tree/a23f4c18a4741a3cde5257e639960ea37bbadd8d/cad) | 15 sub-assemblies + 1 complete machine STL, derived from upstream MJCF/grid transformation;[Generate script](../scripts/export_assembly_stl.py)Read `robot_allcollisions.xml` | This is an assembly preview of the upstream model, not the export result of the new SolidWorks assembly. |
| [Main repository home page](../README.md) / [CAD catalog description](../cad/README.md) | The Chinese and English homepage still points to Feetech v2.0; the CAD catalog description also writes XL330 as v1.0 | The download entrance and version description are lagging behind |
| CAD Repository 3MF | It is still the original project of about 4.9 MB, released on 09-15; the v2.1 submission only changed the README and not the 3MF. | Some Fit STEP modifications have been included, but the integrated tires of v2.1 have not been synchronized. |
| [Training Grid](../software/training/src/mjlab_microduck/robot/microduck/assets/) | Use the original Microduck geometry;[HD1910 Description](../software/training/src/mjlab_microduck/robot/hd1910/README.md)Explicitly preserve local geometry and joint conventions | Inserting the parameters of the Feetech servo model is not equivalent to inserting the new version of the physical structure; the mass and inertia also need to be checked separately. |
| [Web page debugging model](../tools/servo-web/model/model.json) | The source is still marked as `apirrone/microduck_rl robot_allcollisions.xml`, with XL330 mesh; quality in remarks is from official model | Can be used on existing debug displays, but the appearance and center of gravity cannot be considered to have been calibrated by the latest Freetech CAD |

## Confirmed geometric differences

The following table compares the main repository single-piece STL with the corresponding STEP source grid in the existing 3MF of the CAD repository. The metric coordinates of the old STL are first uniformly converted to millimeters. Independent review confirmed that the meshes listed are closed and valid volumes; these differences indicate more than just a name change or a different export file format.

| Parts | Main repository STL | The CAD repository now has 3MF counterpart parts |
|---|---|---|
| Upper leg reinforcement plate | Thickness 1 mm, volume approximately 747.79 mm³ | Thickness 2 mm, volume approximately 1678.08 mm³ |
| `bearing_roll` Rolling bearing gland | Thickness 3 mm, volume approximately 625.28 mm³ | Thickness 3.5 mm, volume approximately 929.25 mm³ |
| Left ankle | Volume approximately 7877.82 mm³ | Volume approximately 6349.67 mm³ |
| Right ankle | Volume approximately 7877.81 mm³ | Volume approximately 6188.97 mm³ |

This is**Main repository STL and existing 3MF**A direct comparison that does not present the results of this round of re-exports from all v2.1 SolidWorks source files. The free version of the left and right upper legs, lower legs, yaw2roll, etc. also has CAD modification records and STEP sources. Version mapping should be established together instead of just judging by the file name.

## There are still two things to distinguish between v2.1 and the printing package.

1. **Composite tires are a variant of roller skating.** v2.1 release notes are to be separated `rim` and `tire` Merged into TPU integrated tires; it cannot be said that all parts of the entire walking machine were modified in 09-25.
2. **CAD Repository 3MF has not kept up with this change.** Both remote and local 3MF Git blobs are `796b092c754e8c7041a4ca5495d01757c56c5266`; `Metadata/model_settings.config` Still has 4 rims, 4 tires, no fitted tires. This 3MF cannot be called a v2.1 complete printing package. This round does not additionally verify whether the MakerWorld online project has been updated.

In addition, 10 STEP packages for v2.1 have been downloaded and verified: SHA256 is `57dd4a2a191bedbf01a4916bc4df34bba6c175793b532ebecc7a1e1aed8c2ca0`, consistent with the GitHub attachment digest. Compare one by one with the 9 packages of v2.0:

- **7 items with the same content**: Reinforcement plate,`99-yaw_roll_motion`, gland, left and right upper legs, free calf,`yaw2roll`.
- **3 new files added**: Feetech left ankle, right ankle, fitted tires.
- **Package no longer contains 2 pieces**:None `-FT` suffix of calf and `trunk_base_ Torso Base-FT.STEP`.

Therefore "9 STEPs plus a tire" is not enough to fully describe the accessory changes; the missing trunk base STEP cannot be understood as the elimination of this physical part. The complete SolidWorks v2.1 assembly reference is not turned on piece by piece for verification this round and should be checked during subsequent exports.

## Things to check when actually modifying the model later

This time the user chooses to unify it to the CAD repository for maintenance and does not create a separate printing package in the main repository. If you update the CAD repository or training model in the future, you still need to check the following items:

1. Clarify the XL330 and Feetech versions in the CAD repository to avoid mixing the matching parts of the two sets of servos; maintain the link entry in the main repository.
2. Establish part mapping based on the complete set of CAD v2.1 source files. First check the ankles, lower legs, reinforcement plates, glands, left and right upper legs and trunk mounting parts for walking, and then process the wheel sliding tires separately.
3. Export STL from the confirmed CAD, check the units, left and right parts, hole positions and quantities, and then update the 3MF, BOM and download entry. You can't just rename the old STL file or change the link to v2.1 and it's done.
4. Finally update the assembly preview and web model; on the training side, joint coordinates, collision bodies, mass/centre of mass/inertia must be additionally calibrated, and model inspection must be completed before training. The printed mesh cannot be directly covered.

The original verification file is saved in the local temporary directory `microduck-cad-audit-20260928`, containing release metadata, main repository STL hash match table, and piece-by-piece comparison of the two STEP packages.
