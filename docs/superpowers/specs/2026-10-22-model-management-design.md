# Studio model management

The user has confirmed UI-08 and explicitly requested implementation on 2026-10-22. The goal is to put the model that has been trained and exported on the computer into a duck, and then choose to use, name, change the controller keys, delete and restore the default, without requiring the user to re-burn the system image.

## Usage process

Go directly to the overview "Management" `#/models`. The top is the import button and a brief description; the list distinguishes between built-in defaults and self-imported ones, showing the name, purpose, whether it is currently selected, whether it is being executed, and the keys. Installation does not automatically enable or power on. Paths, hashes and training details are displayed collapsed. Weight and exported duck files are retained in the original settings page and are not mixed into model management.

Import supports ZIP or tar.gz of the existing deployment export directory: a policy.onnx, manifest.json, deployment-contract.json, and optional execution configuration for the model. Real ONNX preflight that checks archive boundaries, file identity, usage, and main program before installation; failures do not appear in the list of available models. Name is editable; overwriting of system files or existing models is prohibited.

Select and reuse robot.loadPolicy; success is based on the readback of robot.policies. Accepted cannot be regarded as success. Failed attempts to restore the old path and truthfully report the rollback results. The basic built-in path is saved as the default recovery source to avoid custom_only's general reset from mistakenly pointing to other official models.

The handle buttons use A, Conflicts clearly show the original action, and the user chooses to replace it before writing it. Actions are separated from model uses, and walking is not a skill that can be executed with just one click.

Self-imported models are allowed to be deleted; if they are still referenced by slots or key purposes, please explicitly request to switch/restore to default, leaving no dangling references. Built-in files do not provide a deletion entry. Reject switching and other running configuration changes when in motion/unconfirmed unloading, and retain the existing emergency stop and basic buttons.

## Architecture

- All imported files are under state/models writable by Studio users, defaulting to /var/lib/microduck-studio/models. No need to add root helper permissions.
- model_package.py: File security extraction, static contract checking, calling robotd validate-policy; no hardware connection.
- models.py: library metadata, default sources, installation, rename, deletion, run-side RPC and readback confirmation.
- app.py: Same origin/session/HTTP interface after CSRF verification, streaming upload size limit, serialization changes.
- models.js: independent management page. Existing tune.js overview cards link to this page instead.

## HTTP Contract

GET /api/models returns {ok:true,data:View}; POST /api/models/import receives raw ZIP/tar.gz bytes, URL parameters filename, name (optional), requires X-CSRF. POST /api/models/op receives JSON no larger than 32KiB and requires X-CSRF.

Operations: rename{id,name}, select{id,slot}, restore{slot}, delete{id}, bind{button,slot,replace?}, unbind{button}, reset_bindings{}.

Successfully returns {ok:true,data:View}. Failure returns {ok: false, error: Chinese reason, code: optional identifier}, HTTP 400/409/413/503. Select according to the actual error. ModelError is an exception that can be expected by the service layer.

View contains:

```
{
 items:[{id,name,source:'builtin'|'imported',task,suggested_slot,slots:[],running:false,
         buttons:[],can_delete:false,reason:null,sha12,installed:true}],
 slots:[{slot,label,model_id,path,error,default_id}],
 bindings:[{button,label,slot,skill,model_id,default_skill}],
 capabilities:{import:false,select:false,reason:null},
 buttons:[{button,label}],
 error:null
}
```

Models(rd,log,state_dir,tune=None,root='/',validator=None,rpc=None) provides async view(), import_package(path,name='') and handle(args,by=None). Testing can inject validator and rpc; production uses a fixed trusted robotd path and real socket. Testing/demonstration cannot use false success as production confirmation.

## Verification and Delivery

Write the failed use case first and then implement the critical read and write path. File traversal / link / duplicate path / size / hash / incompatibility must be rejected; temporary failure will not leave half installation; default cannot be deleted, and references cannot be deleted; selection and key changes need to be read back, and failure will be rolled back. HTTP authentication session/Origin/CSRF and size; headless browser authentication management entry, import, name, select, rekey, delete and restore. The real machine does not send motion and unrealistic control models, and the actual deployment and loading will be verified based on the current status.
