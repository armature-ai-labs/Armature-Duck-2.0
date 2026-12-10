import { html, useState, useEffect } from './vendor/preact-htm.module.js';
import { FailureDiagnosisCard } from './eval-map.js';
import { copyErrorReport } from './agent-bridge.js';

function formatBytes(n) {
  if (!n || n <= 0) return '0 B';
  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
  let v = n;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i += 1;
  }
  return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function FlasherPage({ api, flasherEnabled }) {
  const [info, setInfo] = useState(null);
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(false);

  const [diskId, setDiskId] = useState('');
  const [imagePath, setImagePath] = useState('');
  const [hostname, setHostname] = useState('');
  const [selectedKeys, setSelectedKeys] = useState(new Set());
  const [passwordAuth, setPasswordAuth] = useState(true);
  const [wifiSsid, setWifiSsid] = useState('');
  const [wifiPsk, setWifiPsk] = useState('');
  const [wifiBand, setWifiBand] = useState('');
  const [openLan, setOpenLan] = useState(true);

  const [inspecting, setInspecting] = useState(false);
  const [inspection, setInspection] = useState(null);
  const [confirmArm, setConfirmArm] = useState(false);

  const [job, setJob] = useState(null);
  const [genBusy, setGenBusy] = useState(false);
  const [handoffBusy, setHandoffBusy] = useState(false);
  const [handoffMsg, setHandoffMsg] = useState('');
  const [remoteInfo, setRemoteInfo] = useState(null);
  const [remoteBusy, setRemoteBusy] = useState(false);
  const [fetchJob, setFetchJob] = useState(null);
  const [tweakTarget, setTweakTarget] = useState('radxa@duck-c4ef.local');
  const [tweakJob, setTweakJob] = useState(null);
  const [tweakBusy, setTweakBusy] = useState(false);
  const [rebuildJob, setRebuildJob] = useState(null);
  const [rebuildBusy, setRebuildBusy] = useState(false);
  const [imuProbe, setImuProbe] = useState(null);
  const [imuBusy, setImuBusy] = useState(false);
  const [syncRes, setSyncRes] = useState(null);

  const probeImu = async () => {
    setImuBusy(true);
    try {
      const r = await api('/api/flash/imu/status');
      if (r.ok && r.data) setImuProbe(r.data);
    } finally { setImuBusy(false); }
  };

  const flashImu = async () => {
    setImuBusy(true);
    try {
      const r = await api('/api/flash/imu/flash', { version: '0.2' }, 45000);
      setImuProbe(r.data || { ok: r.ok, error: r.error });
    } finally { setImuBusy(false); }
  };

  const syncDelta = async () => {
    setTweakBusy(true);
    try {
      const r = await api('/api/flash/sync-robot', { target: tweakTarget }, 20000);
      setSyncRes(r.data || { ok: r.ok, error: r.error });
    } finally { setTweakBusy(false); }
  };

  const refresh = async () => {
    setLoading(true);
    setErr(null);
    try {
      const r = await api('/api/flash/info');
      if (!r.ok) {
        setErr(r.error || 'Flasher API unavailable');
        return;
      }
      setInfo(r.data);
      const disks = r.data.disks || [];
      if (disks.length > 0 && !disks.some((d) => d.id === diskId)) {
        setDiskId(disks[0].id);
      } else if (disks.length === 0) {
        setDiskId('');
      }
      const imgs = r.data.images || [];
      if (!imagePath && imgs.length > 0) {
        setImagePath(imgs[0].path);
      }
      if (!wifiSsid && r.data.detected_wifi_ssid) {
        setWifiSsid(r.data.detected_wifi_ssid);
      }
      if (selectedKeys.size === 0 && (r.data.ssh_keys || []).length > 0) {
        setSelectedKeys(new Set([r.data.ssh_keys[0].public_key]));
      }
    } catch {
      setErr('Failed querying local Flasher service');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (flasherEnabled) refresh();
  }, [flasherEnabled]);

  useEffect(() => {
    if (!job || job.done) return;
    const id = setInterval(async () => {
      try {
        const r = await api(`/api/flash/status?job_id=${encodeURIComponent(job.job_id)}`);
        if (r.ok && r.data) setJob(r.data);
      } catch { /* retry next tick */ }
    }, 800);
    return () => clearInterval(id);
  }, [job?.job_id, job?.done]);

  useEffect(() => {
    if (!fetchJob || fetchJob.done) return;
    const id = setInterval(async () => {
      try {
        const r = await api(`/api/flash/fetch-status?fetch_id=${encodeURIComponent(fetchJob.fetch_id)}`);
        if (r.ok && r.data) {
          setFetchJob(r.data);
          if (r.data.done && r.data.ok && r.data.path) {
            setImagePath(r.data.path);
            refresh();
          }
        }
      } catch { /* retry next tick */ }
    }, 700);
    return () => clearInterval(id);
  }, [fetchJob?.fetch_id, fetchJob?.done]);

  useEffect(() => {
    if (!rebuildJob || rebuildJob.phase === 'done' || rebuildJob.phase === 'failed') return;
    const id = setInterval(async () => {
      try {
        const r = await api(`/api/flash/rebuild-status?rebuild_id=${encodeURIComponent(rebuildJob.rebuild_id)}`);
        if (r.ok && r.data) {
          setRebuildJob(r.data);
          if (r.data.phase === 'done' && r.data.output_xz) {
            setImagePath(r.data.output_xz);
            refresh();
          }
        }
      } catch { /* retry next tick */ }
    }, 1000);
    return () => clearInterval(id);
  }, [rebuildJob?.rebuild_id, rebuildJob?.phase]);

  useEffect(() => {
    if (!tweakJob || tweakJob.phase === 'done' || tweakJob.phase === 'failed') return;
    const id = setInterval(async () => {
      try {
        const r = await api(`/api/flash/tweak-status?tweak_id=${encodeURIComponent(tweakJob.tweak_id)}`);
        if (r.ok && r.data) setTweakJob(r.data);
      } catch { /* retry next tick */ }
    }, 1000);
    return () => clearInterval(id);
  }, [tweakJob?.tweak_id, tweakJob?.phase]);

  const startRebuildImage = async () => {
    setRebuildBusy(true);
    setErr(null);
    try {
      const r = await api('/api/flash/rebuild', { refresh_ota: true });
      if (!r.ok) setErr(r.error || 'Failed starting image rebuild');
      else setRebuildJob(r.data);
    } finally {
      setRebuildBusy(false);
    }
  };

  const startRobotTweak = async () => {
    setTweakBusy(true);
    setErr(null);
    try {
      const r = await api('/api/flash/robot-tweak', {
        target: tweakTarget.trim() || 'radxa@duck-c4ef.local',
        sync_studio: true,
        fix_tls: true,
        restart_studio: true,
      });
      if (!r.ok) setErr(r.error || 'Failed launching robot tweak Terminal handoff');
      else {
        const st = await api(`/api/flash/tweak-status?tweak_id=${encodeURIComponent(r.data.tweak_id)}`);
        if (st.ok && st.data) setTweakJob(st.data);
      }
    } finally {
      setTweakBusy(false);
    }
  };

  const startTrustCa = async () => {
    setTweakBusy(true);
    setErr(null);
    try {
      const host = (tweakTarget.trim().split('@').pop() || 'duck-c4ef.local');
      const r = await api('/api/flash/trust-ca', { host });
      if (!r.ok) setErr(r.error || 'Failed launching Keychain CA trust Terminal handoff');
      else {
        const st = await api(`/api/flash/tweak-status?tweak_id=${encodeURIComponent(r.data.tweak_id)}`);
        if (st.ok && st.data) setTweakJob(st.data);
      }
    } finally {
      setTweakBusy(false);
    }
  };

  if (!flasherEnabled) {
    return html`<div class="board" style="padding:24px;max-width:780px">
      <h1 style="margin:0 0 8px;font-size:24px;font-weight:600">Firmware Flasher & Card Inspector</h1>
      <p style="margin:0 0 12px;color:var(--text-2)">
        Flashing and raw block-device formatting are disabled when Studio is running directly on the robot.
      </p>
      <p style="margin:0;color:var(--text-2)">Launch Host Flasher mode on your workstation or Mac instead:</p>
      <pre style="margin-top:12px;padding:12px;background:var(--bg);border:1px solid var(--line);border-radius:6px;overflow:auto">python3 software/studio/run.py --flasher</pre>
    </div>`;
  }

  const checkRemoteReleases = async () => {
    setRemoteBusy(true);
    setErr(null);
    try {
      const r = await api('/api/flash/remote');
      if (!r.ok) setErr(r.error || 'Failed querying GitHub Releases');
      else setRemoteInfo(r.data);
    } finally {
      setRemoteBusy(false);
    }
  };

  const fetchRemoteAsset = async (asset) => {
    setErr(null);
    const r = await api('/api/flash/fetch', {
      url: asset.url,
      name: asset.name,
      expected_sha256: asset.sha256 || '',
    });
    if (!r.ok) setErr(r.error || 'Failed starting download');
    else setFetchJob(r.data);
  };

  const toggleKey = (pub) => {
    setSelectedKeys((prev) => {
      const next = new Set(prev);
      if (next.has(pub)) next.delete(pub);
      else next.add(pub);
      return next;
    });
  };

  const generateKey = async () => {
    setGenBusy(true);
    setErr(null);
    try {
      const r = await api('/api/flash/ssh-keygen', {});
      if (!r.ok) setErr(r.error || 'Failed generating SSH key');
      else {
        await refresh();
        if (r.data?.public_key) {
          setSelectedKeys((prev) => new Set([...prev, r.data.public_key]));
        }
      }
    } finally {
      setGenBusy(false);
    }
  };

  const runInspect = async () => {
    if (!diskId) return;
    setInspecting(true);
    setErr(null);
    setInspection(null);
    try {
      const r = await api('/api/flash/inspect', { disk_id: diskId });
      if (!r.ok) setErr(r.error || 'Card inspection failed');
      else setInspection(r.data);
    } finally {
      setInspecting(false);
    }
  };

  const startFlash = async () => {
    setConfirmArm(false);
    setErr(null);
    const r = await api('/api/flash/start', {
      disk_id: diskId,
      image_path: imagePath,
      verify_sha256: true,
      provision: {
        hostname,
        ssh_public_keys: Array.from(selectedKeys),
        password_auth: passwordAuth,
        wifi_ssid: wifiSsid,
        wifi_psk: wifiPsk,
        wifi_band: wifiBand,
        open_lan: openLan,
      },
    });
    if (!r.ok) setErr(r.error || 'Failed starting flash job');
    else setJob(r.data);
  };

  const handleJobAction = async (act) => {
    setHandoffMsg('');
    if (act.id === 'eval.copy_report') {
      setHandoffBusy(true);
      try {
        await copyErrorReport(api, 'markdown');
        setHandoffMsg('Copied AI Error Report (Markdown) to clipboard.');
      } finally {
        setHandoffBusy(false);
      }
      return;
    }
    if (act.id === 'flash.terminal_handoff') {
      setHandoffBusy(true);
      setErr(null);
      try {
        const r = await api('/api/flash/terminal-handoff', {
          job_id: job?.job_id || null,
          disk_id: diskId,
          image_path: imagePath,
          provision: {
            hostname,
            ssh_public_keys: Array.from(selectedKeys),
            password_auth: passwordAuth,
            wifi_ssid: wifiSsid,
            wifi_psk: wifiPsk,
            wifi_band: wifiBand,
            open_lan: openLan,
          },
        });
        if (!r.ok) {
          setErr(r.error || 'Failed to launch Terminal handoff');
        } else {
          setHandoffMsg('Terminal.app opened! Approve sudo in Terminal — Studio is watching for completion.');
          if (job?.job_id) {
            const st = await api(`/api/flash/status?job_id=${encodeURIComponent(job.job_id)}`);
            if (st.ok && st.data) setJob(st.data);
          }
        }
      } finally {
        setHandoffBusy(false);
      }
      return;
    }
    if (act.id === 'flash.refresh') await refresh();
    else if (act.id === 'flash.inspect') await runInspect();
  };

  const disks = info?.disks || [];
  const readers = info?.readers || [];
  const noMediaReaders = readers.filter((r) => r.status === 'ejected_or_no_media');
  const selectedDisk = disks.find((d) => d.id === diskId) || null;
  const flashBusy = Boolean(job && !job.done);

  return html`<div style="display:flex;flex-direction:column;gap:16px;max-width:960px">
    <div class="board" style="padding:20px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
      <div>
        <h1 style="margin:0 0 4px;font-size:22px;font-weight:600">Armature Firmware Flasher & Inspector</h1>
        <div style="font-size:13px;color:var(--text-2)">
          Format & flash external microSD media with dynamic SSH, Wi-Fi, and clean boot defaults.
        </div>
      </div>
      <button type="button" class="btn-light" onClick=${refresh} disabled=${loading || flashBusy}>
        ${loading ? 'Scanning…' : 'Refresh Devices'}
      </button>
    </div>

    ${err ? html`<div class="board" style="padding:14px 18px;border-color:#e05252;color:#ff9b9b">${err}</div>` : null}

    ${disks.length === 0 && noMediaReaders.length > 0 ? html`
      <div class="board" style="padding:16px 20px;border-color:var(--accent)">
        <div style="font-weight:600;color:var(--accent);margin-bottom:6px">
          USB Card Reader Detected — No microSD Media Mounted
        </div>
        ${noMediaReaders.map((r) => html`<div style="font-size:13px;color:var(--text-2);margin-top:4px">
          <strong>${r.name}</strong>: ${r.hint}
        </div>`)}
      </div>` : null}

    <div class="board" style="padding:20px;display:flex;flex-direction:column;gap:14px">
      <h2 style="margin:0;font-size:16px;font-weight:600">1. Target Storage & Firmware Image</h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px">
        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>External microSD / Removable Disk (Internal drives excluded)</span>
          <select value=${diskId} onChange=${(e) => setDiskId(e.target.value)} disabled=${flashBusy}
            style="height:38px;padding:0 10px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px">
            ${disks.length === 0 ? html`<option value="">No external removable disk detected</option>` : null}
            ${disks.map((d) => html`<option value=${d.id}>
              ${d.device} — ${d.name} (${formatBytes(d.size_bytes)}) ${d.has_armature ? '[ARMATURE]' : d.has_linux ? '[Linux]' : ''}
            </option>`)}
          </select>
        </label>

        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>Firmware Image (.img.xz / .img)</span>
          <select value=${imagePath} onChange=${(e) => setImagePath(e.target.value)} disabled=${flashBusy}
            style="height:38px;padding:0 10px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px">
            ${(info?.images || []).map((img) => html`<option value=${img.path}>
              ${img.name} (${formatBytes(img.size_bytes)})${img.recommended ? ' ★' : ''}
            </option>`)}
          </select>
        </label>
      </div>

      ${selectedDisk ? html`<div style="font-size:12px;color:var(--text-2)">
        Partitions on ${selectedDisk.device}: ${(selectedDisk.partitions || []).map((p) => `${p.id} (${p.label || p.content || 'raw'} ${formatBytes(p.size_bytes)})`).join(' · ') || 'none'}
      </div>` : null}

      <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
        <button type="button" class="btn-light" onClick=${runInspect} disabled=${!diskId || inspecting || flashBusy}>
          ${inspecting ? 'Inspecting Card…' : 'Inspect Selected Card (Read-Only Diagnostics)'}
        </button>
        <button type="button" class="btn-light" onClick=${checkRemoteReleases} disabled=${remoteBusy || flashBusy}>
          ${remoteBusy ? 'Checking GitHub…' : 'Fetch Latest Release (GitHub)'}
        </button>
      </div>
      ${remoteInfo ? html`<div style="padding:10px 12px;border-radius:6px;background:var(--bg);border:1px solid var(--hair);font-size:12px;display:flex;flex-direction:column;gap:6px">
        ${remoteInfo.available
          ? html`<div>Latest Release <strong>${remoteInfo.tag || 'latest'}</strong>: ${(remoteInfo.assets || []).length === 0 ? 'no .img.xz assets found' : ''}</div>
              ${(remoteInfo.assets || []).map((a) => html`<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
                <span><code>${a.name}</code> (${formatBytes(a.size_bytes)})</span>
                <button type="button" class="btn-light" onClick=${() => fetchRemoteAsset(a)} disabled=${Boolean(fetchJob && !fetchJob.done)}>
                  Download & Verify to Cache
                </button>
              </div>`)}`
          : html`<div style="color:var(--fg-2)">Remote check offline/unavailable: ${remoteInfo.error || 'unknown'}</div>`}
      </div>` : null}
      ${fetchJob ? html`<div style="font-size:12px;color:${fetchJob.error ? 'var(--danger)' : 'var(--accent)'}">
        ${fetchJob.error ? `Download failed: ${fetchJob.error}` : fetchJob.done ? `Downloaded & verified: ${fetchJob.path}` : `Downloading ${fetchJob.name}: ${fetchJob.percent}%`}
      </div>` : null}
    </div>

    ${inspection ? html`<div class="board" style="padding:20px;display:flex;flex-direction:column;gap:12px">
      <h2 style="margin:0;font-size:16px;font-weight:600">Card Boot & SSH Failure Analysis (${inspection.disk?.device})</h2>
      <div style="display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--text-2)">
        <span>Hostname: <strong>${inspection.hostname || 'unknown'}</strong></span>
        <span>Release: <strong>${inspection.current_release || 'unknown'}</strong></span>
        <span>SSH keys: <strong>${inspection.authorized_keys_count ?? 0}</strong></span>
        <span>Wi-Fi profiles: <strong>${Array.isArray(inspection.nm_profiles) ? (inspection.nm_profiles.join(', ') || 'none') : 'unknown'}</strong></span>
      </div>
      ${inspection.debugfs_error ? html`<div style="font-size:13px;color:var(--text-2)">
        ext4 note: ${inspection.debugfs_error}
      </div>` : null}
      <div style="display:flex;flex-direction:column;gap:8px">
        ${(inspection.diagnosis || []).map((f) => html`<div style="padding:10px 12px;border-radius:6px;background:var(--bg);border:1px solid ${f.severity === 'error' ? '#e05252' : f.severity === 'warn' ? 'var(--accent)' : 'var(--line)'}">
          <div style="font-weight:600;font-size:13px">[${f.severity.toUpperCase()}] ${f.title}</div>
          <div style="font-size:13px;color:var(--text-2);margin-top:2px">${f.detail}</div>
          <div style="font-size:12px;color:var(--accent);margin-top:4px">Fix: ${f.remediation}</div>
        </div>`)}
      </div>
      ${inspection.firstboot_log ? html`<details>
        <summary style="cursor:pointer;font-size:13px;color:var(--text-2)">First-boot log excerpt</summary>
        <pre style="margin-top:8px;padding:10px;max-height:220px;overflow:auto;font-size:12px;background:var(--bg);border-radius:6px">${inspection.firstboot_log}</pre>
      </details>` : null}
    </div>` : null}

    <div class="board" style="padding:20px;display:flex;flex-direction:column;gap:14px">
      <h2 style="margin:0;font-size:16px;font-weight:600">2. Dynamic Provisioning (Written to ARMATURE FAT16)</h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px">
        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>Wi-Fi SSID (Optional — leave blank for AP Hotspot only)</span>
          <input type="text" value=${wifiSsid} onInput=${(e) => setWifiSsid(e.target.value)} disabled=${flashBusy}
            placeholder="Your Wi-Fi network name"
            style="height:38px;padding:0 10px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px" />
        </label>
        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>Wi-Fi Passphrase (Scrubbed from ARMATURE after first boot)</span>
          <input type="password" value=${wifiPsk} onInput=${(e) => setWifiPsk(e.target.value)} disabled=${flashBusy}
            placeholder="WPA2/WPA3 passphrase"
            style="height:38px;padding:0 10px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px" />
        </label>
        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>Wi-Fi Band</span>
          <select value=${wifiBand} onChange=${(e) => setWifiBand(e.target.value)} disabled=${flashBusy}
            style="height:38px;padding:0 10px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px">
            <option value="">Auto (2.4 / 5 GHz)</option>
            <option value="bg">2.4 GHz (bg)</option>
            <option value="a">5 GHz (a)</option>
          </select>
        </label>
        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>Custom Hostname (Optional, default duck-XXXX)</span>
          <input type="text" value=${hostname} onInput=${(e) => setHostname(e.target.value)} disabled=${flashBusy}
            placeholder="duck-c4ef"
            style="height:38px;padding:0 10px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:6px" />
        </label>
      </div>

      <div>
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;flex-wrap:wrap;gap:8px">
          <span style="font-size:13px;font-weight:600">SSH Authorized Public Keys (detected from host ~/.ssh)</span>
          <button type="button" class="btn-light" onClick=${generateKey} disabled=${genBusy || flashBusy}>
            ${genBusy ? 'Generating…' : 'Generate Dedicated Key (id_ed25519_armature)'}
          </button>
        </div>
        ${(info?.ssh_keys || []).length === 0
          ? html`<div style="font-size:13px;color:var(--text-2)">No ~/.ssh/*.pub keys found yet. Generate one above or keep SSH password auth enabled below.</div>`
          : html`<div style="display:flex;flex-direction:column;gap:6px">
              ${info.ssh_keys.map((k) => html`<label style="display:flex;align-items:center;gap:8px;font-size:13px">
                <input type="checkbox" checked=${selectedKeys.has(k.public_key)} onChange=${() => toggleKey(k.public_key)} disabled=${flashBusy} />
                <code>${k.name}</code>
                <span style="color:var(--text-2)">${k.comment || k.key_type}</span>
              </label>`)}
            </div>`}
      </div>

      <div style="display:flex;gap:18px;flex-wrap:wrap;font-size:13px">
        <label style="display:flex;align-items:center;gap:8px">
          <input type="checkbox" checked=${passwordAuth} onChange=${(e) => setPasswordAuth(e.target.checked)} disabled=${flashBusy} />
          Keep SSH Password Auth Unlocked (radxa / microduck)
        </label>
        <label style="display:flex;align-items:center;gap:8px">
          <input type="checkbox" checked=${openLan} onChange=${(e) => setOpenLan(e.target.checked)} disabled=${flashBusy} />
          Bind Studio on LAN (0.0.0.0:8000)
        </label>
      </div>

      <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding-top:6px">
        ${!confirmArm
          ? html`<button type="button" onClick=${() => setConfirmArm(true)} disabled=${!diskId || !imagePath || flashBusy}
              style="height:38px;padding:0 20px;border:0;border-radius:var(--radius);background:var(--accent);color:#111110;font-size:14px;font-weight:600;cursor:${!diskId || !imagePath || flashBusy ? 'not-allowed' : 'pointer'};opacity:${!diskId || !imagePath || flashBusy ? .45 : 1}">
              Format, Flash & Provision Card…
            </button>`
          : html`<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
              <span style="font-size:13px;color:var(--danger);font-weight:600">Erase ALL data on ${selectedDisk?.device} (${selectedDisk?.name})?</span>
              <button type="button" onClick=${startFlash}
                style="height:38px;padding:0 18px;border:0;border-radius:var(--radius);background:var(--estop-bg);color:#fff;font-size:14px;font-weight:600;cursor:pointer">Confirm Format & Flash</button>
              <button type="button" class="btn-light" onClick=${() => setConfirmArm(false)}>Cancel</button>
            </div>`}
      </div>
    </div>

    ${job ? html`<div class="board" style="padding:20px;display:flex;flex-direction:column;gap:10px">
      <div style="display:flex;justify-content:space-between;font-size:14px;font-weight:600">
        <span>Flash Job ${job.job_id} · ${job.phase}</span>
        <span>${job.percent || 0}%</span>
      </div>
      <div style="height:8px;background:var(--bg);border-radius:4px;overflow:hidden;border:1px solid var(--line)">
        <div style="height:100%;width:${job.percent || 0}%;background:${job.error ? '#e05252' : 'var(--accent)'};transition:width .25s"></div>
      </div>
      <pre style="margin:0;padding:10px;max-height:200px;overflow:auto;font-size:12px;background:var(--bg);border-radius:6px">${(job.logs || []).join('\n')}</pre>
      ${handoffMsg && !job.done ? html`<div style="font-size:13px;color:var(--accent)">${handoffMsg}</div>` : null}
      ${job.diagnosis ? html`<${FailureDiagnosisCard} err=${job.diagnosis} onAction=${handleJobAction} busyAction=${handoffBusy ? 'flash.terminal_handoff' : ''} />` : null}
    </div>` : null}

    <div class="board" style="padding:20px;display:flex;flex-direction:column;gap:14px">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
        <div style="font-size:15px;font-weight:600">3. Image Builder & Live Robot Tweaks</div>
        <span style="font-size:12px;color:var(--text-2)">
          ${info?.build_env?.can_rebuild ? 'Repo patcher + base.img ready' : 'Terminal robot tweak ready'}
        </span>
      </div>

      <div style="display:grid;grid-template-columns:1fr auto auto;gap:10px;align-items:end">
        <label style="display:flex;flex-direction:column;gap:6px;font-size:13px">
          <span>Robot SSH Target (sync Studio, run phone-tls, restart microduck-studio)</span>
          <input type="text" value=${tweakTarget} onInput=${(e) => setTweakTarget(e.target.value)}
            placeholder="radxa@duck-c4ef.local"
            style="height:36px;padding:0 10px;border-radius:var(--radius);border:1px solid var(--line);background:var(--bg);color:var(--text)" />
        </label>
        <button type="button" onClick=${startRobotTweak} disabled=${tweakBusy} data-agent-action="robot.tweak_handoff"
          style="height:36px;padding:0 14px;border:0;border-radius:var(--radius);background:var(--accent);color:#111110;font-size:13px;font-weight:600;cursor:pointer">
          ${tweakBusy ? 'Opening Terminal…' : 'Deploy Studio & Fix HTTPS on Robot (Terminal)'}
        </button>
        <button type="button" class="btn-light" onClick=${startTrustCa} disabled=${tweakBusy} data-agent-action="robot.trust_ca"
          style="height:36px;padding:0 12px;font-size:13px">
          Trust HTTPS CA on Mac
        </button>
      </div>

      ${tweakJob ? html`<div style="padding:12px;border-radius:6px;background:var(--bg);border:1px solid var(--line);display:flex;flex-direction:column;gap:8px">
        <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:600">
          <span>Robot Tweak ${tweakJob.tweak_id} · ${tweakJob.phase}</span>
          <span>${tweakJob.percent || 0}%</span>
        </div>
        <pre style="margin:0;max-height:140px;overflow:auto;font-size:12px">${(tweakJob.logs || []).join('\n')}</pre>
      </div>` : null}

      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;padding-top:6px;border-top:1px solid var(--line)">
        <div style="font-size:13px;color:var(--text-2)">
          Rebuild <code>microduck-armature-v2.1.img.xz</code>, <code>armature-studio-v2.1-update.tar.gz</code>, and <code>SHA256SUMS</code> with all current Studio & image fixes.
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn-light" data-armature-id="flash.sync_robot" onClick=${syncDelta} disabled=${tweakBusy}>
            Atomic Delta Sync to Robot
          </button>
          <button type="button" class="btn-light" data-armature-id="flash.rebuild" onClick=${startRebuildImage}
            disabled=${rebuildBusy || !info?.build_env?.can_rebuild || (rebuildJob && rebuildJob.phase !== 'done' && rebuildJob.phase !== 'failed')}
            data-agent-action="flash.rebuild">
            ${rebuildJob && rebuildJob.phase !== 'done' && rebuildJob.phase !== 'failed' ? `Rebuilding (${rebuildJob.percent || 0}%)…` : 'Rebuild Patched Image (v2.1)'}
          </button>
        </div>
      </div>

      ${syncRes ? html`<div style="padding:10px;border-radius:6px;background:var(--bg);border:1px solid var(--line);font-size:12px">
        ${syncRes.up_to_date ? 'Robot Studio files match local workspace SHA-256 (0 changed files).' : `Delta Sync queued (${syncRes.changed_count ?? '?'} changed files) for ${syncRes.target}.`}
      </div>` : null}

      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;padding-top:6px;border-top:1px solid var(--line)">
        <div style="font-size:13px;color:var(--text-2)">
          <strong>4. IMU 200 Firmware (ST-Link v2)</strong> — Flash <code>imu_to_dxl.hex</code> (0.2) to STM32G031 over SWD.
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn-light" data-armature-id="flash.imu.probe" disabled=${imuBusy} onClick=${probeImu}>
            ${imuBusy ? 'Checking…' : 'Probe ST-Link v2'}
          </button>
          <button type="button" class="btn-dark" data-armature-id="flash.imu.flash" disabled=${imuBusy} onClick=${flashImu}>
            Flash IMU 200 (0.2)
          </button>
        </div>
      </div>

      ${imuProbe ? html`<pre style="margin:0;padding:10px;max-height:130px;overflow:auto;font-size:12px;background:var(--bg);border-radius:6px">${JSON.stringify(imuProbe, null, 2)}</pre>` : null}

      ${rebuildJob ? html`<div style="padding:12px;border-radius:6px;background:var(--bg);border:1px solid var(--line);display:flex;flex-direction:column;gap:8px">
        <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:600">
          <span>Image Rebuild ${rebuildJob.rebuild_id} · ${rebuildJob.phase}</span>
          <span>${rebuildJob.percent || 0}%</span>
        </div>
        <div style="height:6px;background:var(--panel-2);border-radius:4px;overflow:hidden">
          <div style="height:100%;width:${rebuildJob.percent || 0}%;background:${rebuildJob.error ? '#e05252' : 'var(--accent)'};transition:width .25s"></div>
        </div>
        <pre style="margin:0;max-height:160px;overflow:auto;font-size:12px">${(rebuildJob.logs || []).join('\n')}</pre>
      </div>` : null}
    </div>
  </div>`;
}
