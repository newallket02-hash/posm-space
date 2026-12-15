#!/usr/bin/env node
// Dùng: GEMINI_API_KEY=... node vit-xanh-auto/run.mjs "chủ đề hoặc nội dung bài viết"
// Kết quả nằm trong vit-xanh-auto/out/<thời gian>/: script.json, tts.wav, status.txt
import { mkdir, writeFile } from 'node:fs/promises';
import { generateScript, synthesize, statusText } from './lib.mjs';

const input = process.argv.slice(2).join(' ').trim();
if (!input) { console.error('Thiếu chủ đề. Ví dụ: node run.mjs "Vì sao uống cà phê sau 2 giờ chiều khó ngủ"'); process.exit(1); }

const dir = new URL(`./out/${new Date().toISOString().replace(/[:.]/g, '-')}/`, import.meta.url);
await mkdir(dir, { recursive: true });

console.log('1/2 Đang viết kịch bản...');
const script = await generateScript(input);
await writeFile(new URL('script.json', dir), JSON.stringify(script, null, 2));
await writeFile(new URL('status.txt', dir), statusText(script));
console.log('   Tiêu đề:', script.title_ko, '|', script.title_vi);

console.log('2/2 Đang tạo giọng đọc (Gemini TTS)...');
const { wav, seconds } = await synthesize(script.tts_normalized);
await writeFile(new URL('tts.wav', dir), wav);
console.log(`   Độ dài audio: ${seconds.toFixed(1)}s`);
if (seconds < 28 || seconds > 47) console.warn('   CẢNH BÁO: ngoài khoảng 30-45s, cân nhắc viết lại kịch bản.');

console.log('Xong:', dir.pathname);
