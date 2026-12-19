import { useRef, useEffect, useState } from "react";
import { Camera } from "lucide-react";
import { api } from "../api";

const modes = {
  businessPhoto: "Business photo",
  businessVideo: "Business video",
  selfieVideo: "Selfie video",
};
const locate = () =>
  new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject(Error("Location unavailable."));
    navigator.geolocation.getCurrentPosition(
      ({ coords, timestamp }) =>
        resolve({
          lat: coords.latitude,
          lon: coords.longitude,
          accuracy: coords.accuracy,
          fix: timestamp,
        }),
      () =>
        reject(
          Error(
            "Location required to capture. Allow location and retry, or skip for review.",
          ),
        ),
      { enableHighAccuracy: true, maximumAge: 0, timeout: 12000 },
    );
  });
export function Geo({ value: g }) {
  return g ? (
    <p>
      {g.lat.toFixed(5)}, {g.lon.toFixed(5)} · ±{Math.round(g.accuracy)} m ·{" "}
      {new Date(g.captured).toLocaleString()}
    </p>
  ) : null;
}
export default function LiveCapture({ files, add, block }) {
  const video = useRef(),
    stream = useRef(),
    rec = useRef(),
    timer = useRef(),
    generation = useRef(0);
  const [slot, choose] = useState("businessPhoto"),
    [state, set] = useState("idle"),
    [msg, say] = useState(""),
    [consent, agree] = useState(false);
  const photo = slot === "businessPhoto";
  function release() {
    clearTimeout(timer.current);
    if (rec.current) {
      rec.current.onstop = null;
      if (rec.current.state === "recording") rec.current.stop();
      rec.current = null;
    }
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }
  useEffect(
    () => () => {
      generation.current++;
      release();
    },
    [],
  );
  function reset(message = "") {
    generation.current++;
    release();
    set("idle");
    block(false);
    say(message);
  }
  async function open() {
    const id = ++generation.current;
    block(true);
    set("opening");
    say("Allow camera access for the live preview.");
    try {
      const device = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 960 },
          facingMode: {
            ideal: slot === "selfieVideo" ? "user" : "environment",
          },
        },
        audio: false,
      });
      if (id !== generation.current) {
        device.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current = device;
      video.current.srcObject = device;
      await video.current.play();
      if (id === generation.current) {
        set("preview");
        say(
          "Capture requests a fresh location and saves the result on this computer.",
        );
      }
    } catch {
      if (id === generation.current)
        reset(
          "Cannot start camera. Check permissions and use localhost or HTTPS.",
        );
    }
  }
  async function shoot() {
    const id = generation.current;
    set("locating");
    say("Getting coordinates…");
    try {
      const { token } = await api("camera/" + slot, {});
      const point = await locate();
      if (id !== generation.current) return;
      const v = video.current;
      if (
        !v?.videoWidth ||
        stream.current?.getVideoTracks()[0]?.readyState !== "live"
      )
        throw Error("Camera stopped. Try again.");
      const captured = Date.now();
      const blob = await new Promise((resolve, reject) => {
        if (photo) {
          const c = document.createElement("canvas");
          c.width = v.videoWidth;
          c.height = v.videoHeight;
          c.getContext("2d").drawImage(v, 0, 0);
          c.toBlob(resolve, "image/jpeg", 0.9);
        } else {
          const recorder = (rec.current = new MediaRecorder(stream.current, {
            videoBitsPerSecond: 1800000,
          }));
          const chunks = [];
          recorder.ondataavailable = (e) => chunks.push(e.data);
          recorder.onerror = () =>
            reject(Error("Recording failed. Please retry."));
          recorder.onstop = () =>
            resolve(
              new Blob(chunks, { type: recorder.mimeType.split(";")[0] }),
            );
          recorder.start();
          set("recording");
          say("Recording silently · stops after 8 seconds");
          timer.current = setTimeout(() => {
            if (recorder.state === "recording") recorder.stop();
          }, 8000);
        }
      });
      if (id !== generation.current) return;
      release();
      if (!blob?.size) throw Error("Empty capture. Please retry.");
      set("saving");
      say("Saving capture and coordinates…");
      const body = new FormData();
      body.append(
        "file",
        blob,
        slot +
          "." +
          (photo ? "jpg" : blob.type.includes("mp4") ? "mp4" : "webm"),
      );
      body.append("token", token);
      body.append("stamp", JSON.stringify({ ...point, captured }));
      const file = await api("live", body);
      if (id === generation.current) {
        add(slot, file);
        reset("Saved. Continue to attach this evidence to your profile.");
      }
    } catch (e) {
      if (id === generation.current) reset(e.message);
    }
  }
  return (
    <>
      <p>
        Optional live evidence. Each capture saves a photo or silent clip,
        coordinates, accuracy and time locally. Selected demo lenders receive
        these when you apply. Use a safe test scene. Skip if you prefer not to
        share.
      </p>
      <label className="tick">
        <input
          type="checkbox"
          disabled={state !== "idle"}
          checked={consent}
          onChange={(e) => agree(e.target.checked)}
        />
        I agree to camera and location capture for this demo.
      </label>
      <div className="row">
        {Object.entries(modes).map(([k, name]) => (
          <button
            key={k}
            type="button"
            disabled={state !== "idle"}
            aria-pressed={slot === k}
            style={slot === k ? { background: "#193b88", color: "white" } : {}}
            onClick={() => {
              choose(k);
              say("");
            }}
          >
            {name}
          </button>
        ))}
      </div>
      <video muted autoPlay playsInline ref={video} hidden={state === "idle"} />
      <p role="status">{msg}</p>
      <div className="row">
        {state === "idle" && (
          <button type="button" disabled={!consent} onClick={open}>
            <Camera size={16} /> Open camera
          </button>
        )}
        {state === "preview" && (
          <button type="button" onClick={shoot}>
            {photo ? "Take photo" : "Record clip"}
          </button>
        )}
        {state === "recording" && (
          <button type="button" onClick={() => rec.current?.stop()}>
            Stop & save
          </button>
        )}
        {state !== "idle" && state !== "saving" && (
          <button type="button" onClick={() => reset()}>
            Cancel
          </button>
        )}
      </div>
      {Object.keys(modes).map(
        (k) =>
          files[k] && (
            <div className="line" key={k}>
              <a
                href={"/api/file/" + files[k].id}
                target="_blank"
                rel="noreferrer"
              >
                {modes[k]} ↗
              </a>
              <Geo value={files[k].capture} />
              <button
                type="button"
                disabled={state !== "idle"}
                onClick={() => add(k, undefined)}
              >
                Detach
              </button>
            </div>
          ),
      )}
    </>
  );
}
