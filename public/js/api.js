// Asks the Python backend for results. A newer request of the same kind replaces an older one.
const running = {};
export async function ask(what, body) {
  running[what]?.abort(); const control = running[what] = new AbortController();
  const answer = await fetch(`api/${what.split(':')[0]}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: control.signal });
  if (!answer.ok) throw new Error(`The backend answered ${answer.status}`);
  return answer.json();
}
export const replaced = error => error.name === 'AbortError';
