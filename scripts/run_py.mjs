#!/usr/bin/env node
/**
 * 跨平台 Python 3 自動偵測啟動器（v2.2.1）
 * 解決 Windows 執行 python3 誤跳 Microsoft Store 或找不到指令的問題，
 * 讓 Windows / macOS / Linux 皆可統一執行 npm run seo:audit 與 npm run seo:test。
 */
import { spawnSync } from 'node:child_process';

const args = process.argv.slice(2);
if (args.length === 0) {
  console.error('✗ 用法錯誤：node scripts/run_py.mjs <script.py> [args...]');
  process.exit(1);
}

const isWin = process.platform === 'win32';
const candidates = isWin
  ? [
      { cmd: 'py', prefix: ['-3'] },
      { cmd: 'python', prefix: [] },
      { cmd: 'python3', prefix: [] },
    ]
  : [
      { cmd: 'python3', prefix: [] },
      { cmd: 'python', prefix: [] },
    ];

function resolvePython() {
  for (const cand of candidates) {
    const probe = spawnSync(cand.cmd, [...cand.prefix, '--version'], {
      encoding: 'utf-8',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    if (probe.error || probe.status !== 0) continue;
    const output = `${probe.stdout || ''} ${probe.stderr || ''}`.trim();
    if (/Python\s+3\./i.test(output)) {
      return cand;
    }
  }
  return null;
}

const py = resolvePython();
if (!py) {
  console.error('✗ 找不到可用的 Python 3（最低需求 3.10+）。');
  console.error('  • Windows 請至 python.org 安裝並勾選 "Add python.exe to PATH"，或在系統設定關閉 python3.exe 商店別名。');
  console.error('  • macOS / Linux 請確認 python3 已安裝並位於 PATH 中。');
  process.exit(1);
}

const result = spawnSync(py.cmd, [...py.prefix, ...args], {
  stdio: 'inherit',
});

if (result.error) {
  console.error(`✗ 無法啟動 Python 腳本：${result.error.message}`);
  process.exit(1);
}
process.exit(result.status ?? 1);
