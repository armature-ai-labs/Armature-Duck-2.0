# Unify CAD and models into the supporting repository

**Please come [fanhao375/microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad) Download structural members, assemblies, SolidWorks/STEP source files and print projects.**

This repository is a unified maintenance portal for models, including version selection, assembly BOM, component diagrams and installation instructions. As of 2026-09-28, Feetech HD-1910 is [v2.1](https://github.com/fanhao375/microduck-replica-cad/releases/tag/v2.1), XL330 is [v1.1](https://github.com/fanhao375/microduck-replica-cad/releases/tag/v1.1). Check the servo type and specific accessory version before downloading; see printing precautions [print/README](../print/README.md).

The previous 16 STLs in this directory were assembly previews generated from the upstream MJCF, were not synchronized with the latest physical CAD, and were removed on 2026-09-28. Check Git history when you need to trace back; the latest files are obtained from the supporting repository.

Main repository `assembly-drawings/` The analysis rendering, training model and web debugging model still have upstream geometry and should not be used as the basis for processing or printing of the latest structural parts.[Export script](../scripts/export_assembly_stl.py)Only for upstream model analysis, output to ignored by default `analysis-output/cad-upstream/`.

**English:** CAD assemblies, mechanical parts and print files now have one maintained source: [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad). The old upstream assembly-preview STLs were removed from this directory. Simulation and visualization meshes retained elsewhere are not manufacturing files.
