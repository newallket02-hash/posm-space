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
export function validateScript(s) {
  const errs = [];
  const all = JSON.stringify(s);
  if (/[—–]/.test(all)) errs.push('Có dấu gạch ngang dài (— hoặc –), chỉ được dùng "-" hoặc dấu chấm/phẩy.');
  if (!Array.isArray(s.scenes) || s.scenes.length !== 4) errs.push('Phải có đúng 4 phân cảnh.');
  if (!s.tts_split || !s.tts_normalized) errs.push('Thiếu tts_split hoặc tts_normalized.');
  else if (/[0-9%]|[A-Za-z]/.test(s.tts_normalized)) errs.push('tts_normalized còn chữ số, ký hiệu % hoặc chữ Latin, phải 100% Hangeul.');
  const v = (s.vocab || []).length;
  if (v < 3 || v > 5) errs.push('Từ vựng phải 3 - 5 từ.');
  const tags = (s.tiktok && s.tiktok.hashtags) || [];
  for (const t of ['#파랑이', '#VịtXanh', '#vitxanh']) if (!tags.includes(t)) errs.push('Thiếu hashtag ' + t);
  return errs;
}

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
  return { wav: pcmToWav(pcm), seconds: pcm.length / (SAMPLE_RATE * 2) };
}

export function statusText(s) {
  return `${s.tiktok.caption_ko}\n${s.tiktok.cta_ko}\n\n${s.tiktok.caption_vi}\n\n${s.tiktok.hashtags.join(' ')}`;
}
