import { getStore } from '@netlify/blobs';

/*
  AI parse function for POSM Ms Truc.
  Nhan 1 doan van ban tho (bang so lieu HSSV hoac Chuong trinh 139k/110k)
  va tra ve JSON co cau truc de frontend dien vao form.

  Key XAI dat o bien moi truong XAI_API_KEY tren Netlify (KHONG hardcode).
*/

const XAI_URL = 'https://api.x.ai/v1/chat/completions';
const MODEL = process.env.XAI_MODEL || 'grok-3';

const SYSTEM_PROMPT = `Ban la trinh trich xuat du lieu cho mot bang theo doi kinh doanh spa (tieng Viet).
Nguoi dung se dan 1 doan van ban tho (co the la bang copy tu Excel/Google Sheet, nhieu dong dinh nhau).
Nhiem vu: doc va tra ve JSON THUAN (khong markdown, khong giai thich).

Co HAI loai bang:
1) "promo" = Chuong trinh toi 139k/110k, chi co 1 khung gio 21h-24h.
   Moi ngay co: date (dd/mm/yyyy), thu, sl (so khach goi 139k), moi (% moi), cu (% cu), tk (tong khach).
2) "hssv" = So lieu HSSV theo 3 khung gio trong ngay: s9 (9h-11h), s12 (12h-19h), s19 (19h-24h).
   Moi khung co: sl (so HSSV), moi (% moi), cu (% cu), tk (tong khach cua khung do).

Quy tac:
- Tu phat hien loai bang => truong "type" la "promo" hoac "hssv".
- Voi cac % (moi, cu): tra ve SO NGUYEN khong co dau %. Vi du "10%" => 10.
- Ngay: chuan hoa ve dd/mm/yyyy. Neu chi thay "THANG 8" hoac ngay khong ro nam, hay suy luan nam tu cac ngay khac trong bang.
- Bo qua cac dong tong hop (SUM, #DIV/0!, tieu de). Chi lay cac dong co ngay cu the.
- Neu 1 o trong/khong co so => dung null.
- Voi promo: gia (price) neu doan van co ghi 139k hoac 110k thi tra ve price = 139 hoac 110 (don vi nghin). Neu khong ro, null.

Tra ve JSON dung format:
{
  "type": "promo",
  "price": 139,
  "rows": [
    {"date":"01/07/2026","thu":"Thu 4","sl":37,"moi":10,"cu":90,"tk":872}
  ]
}
hoac
{
  "type": "hssv",
  "rows": [
    {"date":"04/05/2026","thu":"Thu 2",
     "s9":{"sl":34,"moi":40,"cu":60,"tk":180},
     "s12":{"sl":53,"moi":60,"cu":40,"tk":332},
     "s19":{"sl":20,"moi":20,"cu":80,"tk":12}}
  ]
}
CHI tra ve JSON, khong kem bat cu chu nao khac.`;

export default async (req) => {
  if (req.method !== 'POST') {
    return json({ error: 'Method not allowed' }, 405);
  }

  const apiKey = process.env.XAI_API_KEY;
  if (!apiKey) {
    return json({ error: 'Chua cau hinh XAI_API_KEY tren Netlify.' }, 500);
  }

  let body = {};
  try { body = await req.json(); } catch (e) {}
  const raw = (body && body.text ? String(body.text) : '').trim();
  if (!raw) {
    return json({ error: 'Thieu noi dung (text) de phan tich.' }, 400);
  }
  if (raw.length > 20000) {
    return json({ error: 'Noi dung qua dai (>20000 ky tu).' }, 400);
  }

  let aiResp;
  try {
    const r = await fetch(XAI_URL, {
      method: 'POST',
      headers: {
        'Authorization': 'Bearer ' + apiKey,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        model: MODEL,
        temperature: 0,
        response_format: { type: 'json_object' },
        messages: [
          { role: 'system', content: SYSTEM_PROMPT },
          { role: 'user', content: raw }
        ]
      })
    });
    if (!r.ok) {
      const errTxt = await r.text().catch(() => '');
      return json({ error: 'Loi tu xAI API (' + r.status + ')', detail: errTxt.slice(0, 500) }, 502);
    }
    aiResp = await r.json();
  } catch (e) {
    return json({ error: 'Khong goi duoc xAI API: ' + (e && e.message ? e.message : e) }, 502);
  }

  let content = '';
  try {
    content = aiResp.choices[0].message.content || '';
  } catch (e) {
    return json({ error: 'Phan hoi AI khong hop le.' }, 502);
  }

  let parsed;
  try {
    parsed = JSON.parse(content);
  } catch (e) {
    const m = content.match(/\{[\s\S]*\}/);
    if (m) { try { parsed = JSON.parse(m[0]); } catch (e2) {} }
  }
  if (!parsed || !parsed.type || !Array.isArray(parsed.rows)) {
    return json({ error: 'AI khong tra ve JSON dung dinh dang.', rawContent: content.slice(0, 800) }, 502);
  }

  return json({ ok: true, result: parsed });
};

function json(obj, status) {
  return new Response(JSON.stringify(obj), {
    status: status || 200,
    headers: { 'content-type': 'application/json', 'cache-control': 'no-store' }
  });
}
