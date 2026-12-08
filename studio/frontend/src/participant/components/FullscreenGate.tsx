import { useEffect, useId, useState } from "react";

/** Puts the page into full screen; a browser allows this only inside a click or key press. */
export function enterFullscreen(): void {
  if (!document.fullscreenEnabled || document.fullscreenElement) return;
  void document.documentElement.requestFullscreen().catch(() => undefined);
}

/**
 * With ui.require_fullscreen, covers the page whenever the browser is not in full screen (after
 * Escape, a reload or a switch away), and offers to go back. A browser without the Fullscreen
 * API is not blocked.
 */
export function FullscreenGate({ required }: { required: boolean }) {
  const titleId = useId();
  const [inFullscreen, setInFullscreen] = useState(() => document.fullscreenElement !== null);

  useEffect(() => {
    const onChange = () => setInFullscreen(document.fullscreenElement !== null);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  if (!required || !document.fullscreenEnabled || inFullscreen) return null;
  return (
    <div className="fullscreen-gate" role="dialog" aria-modal="true" aria-labelledby={titleId}>
      <div className="fullscreen-gate-card">
        <h2 id={titleId}>Full screen</h2>
        <p>This study runs in full screen, so that only the study is on the screen.</p>
        <button type="button" className="btn primary" autoFocus onClick={enterFullscreen}>
          Continue in full screen
        </button>
      </div>
    </div>
  );
}
