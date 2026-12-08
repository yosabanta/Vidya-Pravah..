/* VidyaPravah — Browser Face Detection, 68-Landmark EAR Blink & Embedding Extraction
 * Privacy guarantee:
 * - Camera frames stay strictly in browser memory.
 * - Never writes embeddings to localStorage or sessionStorage.
 * - Never logs face vectors or camera images to console.
 */
(function (global) {
  'use strict';

  const CDN_MODEL_URL = 'https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.14/model';
  let modelsLoaded = false;
  let loadPromise = null;

  function resolveLocalModelsPath() {
    if (global.VP && global.VP.router && typeof global.VP.router.resolvePath === 'function') {
      return global.VP.router.resolvePath('models').replace(/\/+$/, '');
    }
    return '../../models';
  }

  async function ensureTfBackend(api) {
    if (!api.tf) return;
    if (typeof api.tf.getBackend === 'function' && api.tf.getBackend()) {
      await api.tf.ready();
      return;
    }
    const candidates = ['webgl', 'cpu'];
    for (const backend of candidates) {
      try {
        if (typeof api.tf.setBackend === 'function') {
          const ok = await api.tf.setBackend(backend);
          if (ok !== false) {
            await api.tf.ready();
            if (!api.tf.getBackend || api.tf.getBackend()) return;
          }
        }
      } catch (_) {
        /* fallback to next TensorFlow.js backend */
      }
    }
    await api.tf.ready();
  }

  async function loadModelsFrom(baseUrl) {
    const api = global.faceapi;
    if (!api) {
      throw new Error('face-api.js library failed to load.');
    }
    await ensureTfBackend(api);
    await Promise.all([
      api.nets.tinyFaceDetector.loadFromUri(baseUrl),
      api.nets.faceLandmark68TinyNet.loadFromUri(baseUrl),
      api.nets.faceRecognitionNet.loadFromUri(baseUrl)
    ]);
  }

  async function ensureModelsLoaded() {
    if (modelsLoaded) return true;
    if (loadPromise) return loadPromise;

    loadPromise = (async () => {
      const localUrl = resolveLocalModelsPath();
      try {
        await loadModelsFrom(localUrl);
      } catch (localErr) {
        await loadModelsFrom(CDN_MODEL_URL);
      }
      modelsLoaded = true;
      return true;
    })();

    try {
      return await loadPromise;
    } catch (err) {
      loadPromise = null;
      throw err;
    }
  }

  function ptDist(a, b) {
    const dx = a.x - b.x;
    const dy = a.y - b.y;
    return Math.hypot(dx, dy);
  }

  function computeEyeAspectRatio(eye) {
    if (!Array.isArray(eye) || eye.length < 6) return 0;
    const v1 = ptDist(eye[1], eye[5]);
    const v2 = ptDist(eye[2], eye[4]);
    const h = ptDist(eye[0], eye[3]);
    if (h <= 1e-6) return 0;
    return (v1 + v2) / (2.0 * h);
  }

  async function analyzeVideoFrame(videoEl) {
    if (!videoEl || videoEl.readyState < 2 || !videoEl.videoWidth) {
      return { ok: false, faceCount: 0, reason: 'Waiting for camera video stream...' };
    }
    await ensureModelsLoaded();
    const api = global.faceapi;
    const options = new api.TinyFaceDetectorOptions({ inputSize: 320, scoreThreshold: 0.45 });
    const detections = await api
      .detectAllFaces(videoEl, options)
      .withFaceLandmarks(true)
      .withFaceDescriptors();

    if (!detections || detections.length === 0) {
      return {
        ok: false,
        faceCount: 0,
        reason: 'No face detected. Center your face in the frame with clear lighting.'
      };
    }
    if (detections.length > 1) {
      return {
        ok: false,
        faceCount: detections.length,
        reason: `Multiple faces detected (${detections.length}). Only one person may be visible.`
      };
    }

    const det = detections[0];
    const box = det.detection.box;
    const score = det.detection.score;
    if (score < 0.55 || box.width < 70 || box.height < 70) {
      return {
        ok: false,
        faceCount: 1,
        score,
        reason: 'Face is too small or unclear. Move closer and improve front lighting.'
      };
    }

    const leftEar = computeEyeAspectRatio(det.landmarks.getLeftEye());
    const rightEar = computeEyeAspectRatio(det.landmarks.getRightEye());
    const ear = Number(((leftEar + rightEar) / 2.0).toFixed(4));

    return {
      ok: true,
      faceCount: 1,
      score: Number(score.toFixed(3)),
      ear,
      descriptor: Array.from(det.descriptor)
    };
  }

  global.VP = global.VP || {};
  global.VP.biometric = {
    ensureModelsLoaded,
    computeEyeAspectRatio,
    analyzeVideoFrame
  };
})(window);
