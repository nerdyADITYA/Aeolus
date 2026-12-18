import { useEffect, useState } from 'react';
import { getHealth } from '../api/endpoints.js';

// Aditya: the backend says in /api/health whether it is the read-only online demo. Asked once per page load; if the call fails the
// app behaves as a normal (non-demo) install, so the error handling of the other requests stays the only place that reports it.
let pending = null;

export function useDemo() {
  const [demo, setDemo] = useState(false);
  useEffect(() => {
    let live = true;
    pending ??= getHealth().then((h) => !!h?.demo, () => false);
    pending.then((v) => live && setDemo(v));
    return () => { live = false; };
  }, []);
  return demo;
}
