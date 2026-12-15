#!/usr/bin/env node
// Dùng: GEMINI_API_KEY=... node vit-xanh-auto/run.mjs "chủ đề hoặc nội dung bài viết"
// Chạy thử không cần key giọng: VX_FAKE_TTS=1 (vẫn cần key để viết kịch bản; hoặc --script file.json dùng kịch bản có sẵn)
// Kết quả trong vit-xanh-auto/out/<thời gian>/: script.json, voice.wav, video.mp4, status.txt
import { mkdir, writeFile, readFile } from 'node:fs/promises';
import { generateScript, buildVideo, statusText, ttsSplit, ttsNormalized, validateScript } from './lib.mjs';

const args = process.argv.slice(2);
const si = args.indexOf('--script');
const scriptFile = si >= 0 ? args.splice(si, 2)[1] : null;
const input = args.join(' ').trim();
if (!input && !scriptFile) { console.error('Thiếu chủ đề. Ví dụ: node run.mjs "Vì sao uống cà phê sau 2 giờ chiều khó ngủ"'); process.exit(1); }

const dir = new URL(`./out/${new Date().toISOString().replace(/[:.]/g, '-')}/`, import.meta.url);
await mkdir(dir, { recursive: true });

console.log('1/3 Kịch bản...');
const script = scriptFile ? JSON.parse(await readFile(scriptFile, 'utf8')) : await generateScript(input);
const errs = validateScript(script);
if (errs.length) { console.error('Kịch bản vi phạm quy tắc:\n- ' + errs.join('\n- ')); process.exit(1); }
await writeFile(new URL('script.json', dir), JSON.stringify(script, null, 2));
await writeFile(new URL('tts_split.txt', dir), ttsSplit(script));
await writeFile(new URL('tts_normalized.txt', dir), ttsNormalized(script));
await writeFile(new URL('status.txt', dir), statusText(script));
console.log('   Tiêu đề:', script.title_ko, '|', script.title_vi);

console.log('2/3 Giọng đọc + 3/3 Dựng video...');
const out = await buildVideo(script, dir);
console.log('Xong:', out);
