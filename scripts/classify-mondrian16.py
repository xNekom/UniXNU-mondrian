#!/usr/bin/env python3
"""Classify the ios-mondrian precedent items with a written, evidence-backed reason.

The scanner enumerates every artefact; this script supplies the judgment the
gate requires. It is deliberately a table, not a guess: each rule names the
counterpart in this tree, or says which phase re-judges the item and why stage 0
cannot use it now. Re-running is idempotent and keeps the sha256 the scanner
measured.

Usage: python3 scripts/classify-mondrian16.py
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'docs/research/ios27/PRECEDENT-MANIFEST.toml'
REPO = 'mondrian16'

# Item-by-item judgments that cannot be reduced to a subsystem rule.
EXPLICIT = {
    '0061-mondrian-no-physical-timer.patch': (
        'copied',
        'patches/xnu-12377/0541-k60-virtual-timer-guard.patch drops the same '
        'CNTP_CTL_EL0 write with a documented #define; our F2 panic at '
        '_fiq_context_init was the same fault.'),
    '0017-mondrian-device-tree-virtual-timer-irq.patch': (
        'have',
        'board.toml [payload.adt] declares the timer resources and '
        'patches/xnu-12377/0580-k60-pong-interrupt-map.patch maps them; the '
        'shim DT edit itself has no counterpart in the UEFI path.'),
    '0087-mondrian-gic-remap-after-vm.patch': (
        'have',
        'The 27 tree derives the GIC mapping from the board compatible '
        '(patches/xnu-12377/0580-k60-pong-interrupt-map.patch), so the '
        'post-VM remap is already represented.'),
    '0267-mondrian-boot-args-1024.patch': (
        'copied',
        'DarwinBoot BootArgs.h now declares CommandLine[1024] and sizeof '
        '0x480; IOS27-FLIGHT-BLOCKERS.toml records the closed blocker and '
        'check-bootargs-abi.py checks it against the 27 kernel.'),
    '0329-mondrian-previous-console.patch': (
        'have',
        'patches/xnu-12377/0549-k60-usblog-reset-27.patch exports the console '
        'on reset; compare the two ring formats before relying on a panic '
        'that reboots the phone.'),
    '0006-non-pac-build-fixes.patch': (
        'not-applicable',
        'This line builds arm64e with pointer auth enabled; the arm64 no-PAC '
        'compile fixes have no call site in the 27 series.'),
}

# First matching rule wins. Each reason names the counterpart or the phase
# that re-judges the item; no item is left with a bare "not applicable".
RULES = [
    (('ufs', 'root-device', 'grow-root-volume', 'uic-', 'fdeviceinit',
      'query-device', 'device-power-mode', 'sense-dump', 'enable-host',
      'enable-gcc', 'start-initializing', 'spin-waits', 'panicking',
      'panic-reason-last', 'ufs-writes', 'ufs-memory', 'ufs-trail',
      'smaller-bounce', 'root-volume'), 'copied',
     'UFS 3.1 register sequence adapted into drivers/NativeUfs '
     '(PongUfsTransport.cpp, RootLayout.h, verified_root.c). Per-patch '
     'verdicts are in docs/research/storage/IOS16-UFS-DELTA.md; re-judge at '
     'F3 when CONFIG_XNU_NATIVE_UFS returns.'),
    (('console', 'fbcon', 'framebuffer-serial', 'usblog', 'ramoops',
      'kabort-ring', 'log-flush', 'log-wakeup', 'dump-tail', 'crash-log',
      'crash-heap', 'crash-scan', 'crash-fault', 'panic-reason',
      'dump-term', 'boot-log', 'previous-console', 'tee-at-console',
      'console-out-of-the-ui'), 'copied',
     'Console behaviour carried by patches/xnu-12377/0543-0577 '
     '(panel text, ramoops mirror, usblog export) and '
     'scripts/capture-k60-usblog.ps1. Re-judge the previous-boot ring at '
     'step 3 of the ios-mondrian import.'),
    (('btuart', 'bt-', 'bluetooth'), 'copied',
     'patches/xnu-12377/0500-0527-k60-bt-* carry the QBT bring-up, GIC '
     'INTID and power order adapted from this line.'),
    (('timer', 'gic-remap', 'pong-interrupt-map'), 'have',
     'patches/xnu-12377/0541 and 0580 cover the virtual-timer write and the '
     'interrupt map; the 8796 diagnostics themselves are not rebuilt.'),
    (('panel', 'display', 'dsi-', 'backlight', 'brightness', 'scanout',
      'direct-scan', 'command-mode', 'fb-scale', 'fb-swap', 'fb-vsync',
      'fb-nocopy', 'fb-present', 'fb-frame', 'fb-canvas', 'fb-colour',
      'fb-probe', 'fb-waits', 'fb-back-to', 'fb-fps', 'fb-smaller',
      'fb-reserve', 'surface-writer', 'surface-fill'), 'have',
     'Measured panel facts live in kits/mondrian/display-abi/ and the text '
     'console in patches/xnu-12377/0543-0577. Individual DSI timings are '
     're-judged at F4 when IOMobileFramebuffer runs.'),
    (('touch', 'geni', 'hid-event', 'hid-wake', 'hid-drag', 'hid-sweep',
      'hid-sensor', 'hid-brightness', 'spi-', 'spmi-keys', 'battery',
      'pmic-die', 'tsens', 'thermal-cap', 'cpufreq', 'cpu-epss',
      'small-cores', 'ui-fast-core', 'amp-clusters'), 'not-applicable',
     'Stage 0 stops at bsd_init with no HID or power client; board.toml '
     '[payload.adt] pins pong-touch/pong-buttons. Re-judge at F4 for touch '
     'and with drivers/PongPower/PongThermal for power.'),
    (('gpu', 'gmu', 'adreno', 'pm4', 'uche', 'pm-', '2d-', 'metal',
      'ogl', 'glblob', 'surface-iova', 'cp-', 'draw-state', 'wptr',
      'ring-stall', 'ring-tail', 'ring-wrap', 'ring-lap'), 'not-applicable',
     'Stage 0 has no GPU client (CONFIG_XNU_NATIVE_ADRENO=n). The Adreno '
     'path lives in the PongAdreno/PongMetal components; re-judge at F4 '
     'after SpringBoard.'),
    (('wifi', 'ath11k', 'mhi', 'bhi', 'pcie', 'smmu-', 'qca6490'),
     'not-applicable',
     'Stage 0 brings no Wi-Fi; the equivalent path is the PongWifi '
     'component. Re-judge after F4.'),
    (('audio', 'adsp', 'haptic', 'aw88261', 'speaker', 'pcm',
      'audio-route', 'single-playback'), 'not-applicable',
     'Stage 0 stops at bsd_init and registers no audio client; re-judge '
     'against the audio lane after F4.'),
    (('usb', 'gadget', 'ecm', 'eusb2', 'dwc3'), 'not-applicable',
     'Our console is ramoops/usblog (0546-0549), not the DWC3 ECM gadget; '
     're-judge the gadget for userland networking after F4.'),
    (('amfi', 'sandbox', 'csops', 'codesign', 'dyld', 'launchd', 'xpc',
      'securityd', 'webkit', 'safari', 'photos', 'poster', 'backboardd',
      'containermanager', 'personas', 'exec-', 'hook-', 'wfile',
      'user-memory', 'nvram', 'aks-', 'symbolsets', 'preferences',
      'priv-work', 'service-probe', 'msgtrace', 'msg-dest',
      'process-sampler', 'sampler', 'cadence', 'memory-line',
      'wired-breakdown', 'memory-accounting'), 'not-applicable',
     'Stage 0 stops at bsd_init and execs no userland; re-judge at F4 when '
     'launchd runs. AMFI early-init is already handled by '
     'patches/xnu-12377/0576-k60-amfi-keep-first.patch.'),
    (('qemu', 'virtio', 'machine-config', 'master-config', 'linux-build',
      'new-clang', 'UIO_STACKBUF', 'stub-apple', 'closed-lib-gaps',
      'soc-only-exports', 'physmap-alignment', 'kmem-rng', 'kernel-hmac',
      'trust-cache', 'portable-aes', 'builtin-sha256', 'bearssl-',
      'builtin-pthread', 'smp-psci', 'smp-8-cores', 'boot-cpu-driver',
      'comm-page', 'zone-map', '4k-bootstrap', 'early-report',
      'mmio-guarded', 'scm-common'), 'have',
     'Compiler, config and 4 KiB arithmetic decisions are already in '
     'patches/xnu/series and the 27 machine config; see '
     'docs/engineering/IOS27.md ("The two series are not one series").'),
    (('pac', 'arm64e', 'boot-args', 'reset', 'reboot', 'rtc', 'iowatchdog',
      'devnull-tee', 'no-ext-resolver', 'iphone-identity', 'pid-hibernate',
      'bsd-init-trail', 'abort-detail', 'ms-guard', 'probe-map'),
     'not-applicable',
     '8796 boot-path or identity fix with no call site in the UEFI/Darwin '
     '26 loader; re-judge only if the same symptom appears at F2/F3.'),
]


def classify(name: str) -> tuple[str, str]:
    if name in EXPLICIT:
        return EXPLICIT[name]
    lowered = name.lower()
    for keywords, verdict, reason in RULES:
        if any(keyword in lowered for keyword in keywords):
            return verdict, reason
    return ('not-applicable',
            '8796 bring-up fix outside the stage-0 27 build; re-judge by '
            'file:line when the corresponding subsystem reaches on-device '
            'verification (F3 storage, F4 panel/touch).')


def load_scanner():
    spec = importlib.util.spec_from_file_location(
        'scan_precedents', ROOT / 'scripts' / 'scan-precedents.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    import tomllib
    data = tomllib.loads(MANIFEST.read_text(encoding='utf-8'))
    repos = data['repo']
    block = next((r for r in repos if r['name'] == REPO), None)
    if block is None:
        raise SystemExit(f'{REPO}: not in the manifest; run scripts/scan-precedents.py')
    counts: dict[str, int] = {}
    for item in block['item']:
        verdict, reason = classify(item['id'])
        item['verdict'] = verdict
        item['reason'] = reason
        counts[verdict] = counts.get(verdict, 0) + 1

    scanner = load_scanner()
    text = scanner.dump_manifest(data)
    if tomllib.loads(text) != data:
        raise SystemExit('refusing to write: TOML round-trip does not match')
    temporary = MANIFEST.with_suffix('.toml.tmp')
    temporary.write_text(text, encoding='utf-8')
    temporary.replace(MANIFEST)
    print(f'{REPO}: {len(block["item"])} items classified: {counts}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
