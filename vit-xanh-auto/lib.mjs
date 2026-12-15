import { SYSTEM_PROMPT } from './prompt.mjs';

const API = 'https://generativelanguage.googleapis.com/v1beta/models';
// Tên model có thể đổi theo thời gian, cho phép ghi đè bằng biến môi trường.
export const TEXT_MODEL = process.env.GEMINI_TEXT_MODEL || 'gemini-2.5-flash';
export const TTS_MODEL = process.env.GEMINI_TTS_MODEL || 'gemini-2.5-flash-preview-tts';
export const TTS_VOICE = process.env.GEMINI_TTS_VOICE || 'Kore';
const SAMPLE_RATE = 24000; // Gemini TTS trả PCM 16-bit mono 24kHz

async function gemini(model, body) {
  const key = process.env.GEMINI_API_KEY;
  if (!key) throw new Error('Thiếu biến môi trường GEMINI_API_KEY');
  const r = await fetch(`${API}/${model}:generateContent`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
    body: JSON.stringify(body),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`Gemini ${model} lỗi ${r.status}: ${JSON.stringify(j).slice(0, 400)}`);
  return j;
}

// ---------- Kiểm tra các quy tắc (Gotchas) của skill ----------
export const sentencesOf = s => (s.scenes || []).flatMap(sc => sc.sentences || []);

export function validateScript(s) {
  const errs = [];
  if (/[—–]/.test(JSON.stringify(s))) errs.push('Có dấu gạch ngang dài (— hoặc –), chỉ được dùng "-" hoặc dấu chấm/phẩy.');
  if (!Array.isArray(s.scenes) || s.scenes.length !== 4) errs.push('Phải có đúng 4 phân cảnh.');
  const sents = sentencesOf(s);
  if (!sents.length) errs.push('Thiếu câu thoại (sentences).');
  sents.forEach((x, i) => {
    if (!x.ko || !x.tts || !x.vi) errs.push(`Câu ${i + 1} thiếu ko/tts/vi.`);
    else {
      if (/[0-9%]|[A-Za-z]/.test(x.tts)) errs.push(`Câu ${i + 1}: tts còn chữ số, % hoặc chữ Latin, phải 100% Hangeul.`);
      if (x.ko.length > 35) errs.push(`Câu ${i + 1}: ko dài ${x.ko.length} ký tự, tối đa 35.`);
      if (x.vi.length > 70) errs.push(`Câu ${i + 1}: vi dài ${x.vi.length} ký tự, tối đa 70.`);
    }
  });
  if (!s.hook_vi || s.hook_vi.length > 45) errs.push('Thiếu hook_vi hoặc dài quá 45 ký tự.');
  const v = (s.vocab || []).length;
  if (v < 3 || v > 5) errs.push('Từ vựng phải 3 - 5 từ.');
  const tags = (s.tiktok && s.tiktok.hashtags) || [];
  for (const t of ['#파랑이', '#VịtXanh', '#vitxanh']) if (!tags.includes(t)) errs.push('Thiếu hashtag ' + t);
  return errs;
}

// 2 khối text TTS như skill gốc (để lưu Sheet / copy tay)
export const ttsSplit = s => sentencesOf(s).map(x => x.ko).join('\n');
export const ttsNormalized = s => sentencesOf(s).map(x => x.tts).join('\n');

// ---------- Bước 1: kịch bản ----------
export async function generateScript(topicOrText) {
  let feedback = '';
  for (let attempt = 1; attempt <= 3; attempt++) {
    const j = await gemini(TEXT_MODEL, {
      systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
      contents: [{ role: 'user', parts: [{ text: topicOrText + feedback }] }],
      generationConfig: { temperature: 0.8, responseMimeType: 'application/json' },
    });
    const txt = j.candidates?.[0]?.content?.parts?.map(p => p.text || '').join('') || '';
    let s;
    try { s = JSON.parse(txt); } catch { feedback = '\n\n[Lần trước JSON không hợp lệ, chỉ trả JSON thuần.]'; continue; }
    const errs = validateScript(s);
    if (!errs.length) return s;
    feedback = '\n\n[Lần trước vi phạm quy tắc, sửa lại:\n- ' + errs.join('\n- ') + ']';
    if (attempt === 3) throw new Error('Kịch bản vẫn vi phạm quy tắc sau 3 lần:\n- ' + errs.join('\n- '));
  }
}

// ---------- Bước 2: giọng đọc ----------
export function pcmToWav(pcm, rate = SAMPLE_RATE) {
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVE', 8);
  h.write('fmt ', 12); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22);
  h.writeUInt32LE(rate, 24); h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34);
  h.write('data', 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}

export async function synthesize(text) {
  if (process.env.VX_FAKE_TTS) { // chạy thử không cần API key: tiếng bíp dài theo số ký tự
    const secs = Math.max(0.6, text.replace(/\s/g, '').length * 0.17), n = Math.round(secs * SAMPLE_RATE), pcm = Buffer.alloc(n * 2);
    for (let i = 0; i < n; i++) pcm.writeInt16LE(Math.round(Math.sin(i / SAMPLE_RATE * 2 * Math.PI * 220) * 5000 * (Math.sin(i / SAMPLE_RATE * 9) > 0 ? 1 : 0.2)), i * 2);
    return { pcm, seconds: secs };
  }
  const j = await gemini(TTS_MODEL, {
    contents: [{ parts: [{ text }] }],
    generationConfig: {
      responseModalities: ['AUDIO'],
      speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: TTS_VOICE } } },
    },
  });
  const b64 = j.candidates?.[0]?.content?.parts?.find(p => p.inlineData)?.inlineData?.data;
  if (!b64) throw new Error('Gemini TTS không trả về audio: ' + JSON.stringify(j).slice(0, 300));
  const pcm = Buffer.from(b64, 'base64');
  return { pcm, seconds: pcm.length / (SAMPLE_RATE * 2) };
}

export function statusText(s) {
  return `${s.tiktok.caption_ko}\n${s.tiktok.cta_ko}\n\n${s.tiktok.caption_vi}\n\n${s.tiktok.hashtags.join(' ')}`;
}

// ---------- Bước 3: dựng video bằng renderer của skill Vịt Xanh ----------
// TTS từng câu một nên biết chính xác giờ bắt đầu/kết thúc, không cần căn nhịp bằng tay.
import { writeFile } from 'node:fs/promises';
import { spawn } from 'node:child_process';
const LEAD = 0.3, GAP = 0.2, TAIL = 1.3, RECAP = 3.5;

export async function buildVideo(script, dirUrl, log = console.log) {
  const dir = dirUrl.pathname, silence = s => Buffer.alloc(Math.round(s * SAMPLE_RATE) * 2);
  const lines = []; const chunks = []; let total = 0, idx = 0;
  const sents = sentencesOf(script);
  for (let i = 0; i < sents.length; i++) {
    const x = sents[i]; log(`   TTS ${i + 1}/${sents.length}`);
    const { pcm, seconds } = await synthesize(x.tts);
    const first = i === 0, last = i === sents.length - 1;
    const dur = (first ? LEAD : 0) + seconds + GAP + (last ? TAIL - GAP : 0);
    const line = { dur: +dur.toFixed(3), speaker: 'duck', ko: x.ko, vi: x.vi, duck: { eyes: first ? 'surprised' : 'open' } };
    if (first) line.hook = { vi: script.hook_vi, ko: x.ko };
    lines.push(line);
    chunks.push(Buffer.concat([silence(first ? LEAD : 0), pcm, silence(dur - (first ? LEAD : 0) - seconds)]));
    total += dur; idx++;
  }
  const recap = script.vocab.slice(0, 3).map(v => `${v.ko}=${v.vi}`).join('|');
  lines.push({ dur: RECAP, speaker: 'duck', duck: { x: 260, scale: 0.8, eyes: 'happy' }, fx: ['recap:' + recap] });
  const voice = new URL('voice.wav', dirUrl);
  await writeFile(voice, pcmToWav(Buffer.concat(chunks)));
  const spec = { cast: ['duck'], bg: 'plain', bgm: 'cute', title_ko: script.title_ko, title_vi: script.title_vi, voice: voice.pathname, lines };
  await writeFile(new URL('render.json', dirUrl), JSON.stringify(spec, null, 2));
  const out = dir + 'video.mp4', py = new URL('./render/vitxanh_duo.py', import.meta.url).pathname;
  await new Promise((res, rej) => {
    const p = spawn('python3', [py, dir + 'render.json', out], { stdio: 'inherit' });
    p.on('exit', c => c === 0 ? res() : rej(new Error('Renderer lỗi, mã ' + c)));
  });
  return out;
}
