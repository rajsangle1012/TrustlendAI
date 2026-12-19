export async function api(path, body, method) {
  const file = body instanceof FormData;
  const response = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: file ? {} : { "Content-Type": "application/json" },
    body: file ? body : JSON.stringify(body),
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result)
    throw Error(
      result?.detail?.[0]?.msg ||
        result?.detail ||
        "Cannot reach the API. Start the backend and try again.",
    );
  return result;
}
export function upload(file) {
  const data = new FormData();
  data.append("file", file);
  return api("file", data);
}
export const money = (n) => "₹" + Number(n).toLocaleString("en-IN");
export function checks(p) {
  const f = p.files || {};
  return [
    ["Identity samples", !!(f.panFile && f.aadhaarFile)],
    [
      "Business registration",
      !!(f.registrationFile || f.udyamFile || f.gstFile),
    ],
    ["Bank simulation", !!p.consent],
    ["Business photo", !!f.businessPhoto],
    ["Selfie video", !!f.selfieVideo],
    ["Location shared", !!p.location],
  ];
}
export const coverage = (p) =>
  Math.round((100 * checks(p).filter((x) => x[1]).length) / 6);
