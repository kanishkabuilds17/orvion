import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import type { OrvionPhase } from "../types";

interface VolumetricNucleusProps {
  phase: OrvionPhase;
  audioLevel: number; // 0..1
  onActivateMic?: () => void;
  isListening?: boolean;
}

const VERTEX_SHADER = /* glsl */ `
  uniform float uTime;
  uniform float uPulse;
  varying vec3 vNormal;
  varying vec3 vWorldPos;
  varying float vDisplacement;

  float waveNoise(vec3 p) {
    return sin(p.x * 3.1 + uTime * 1.4) *
           cos(p.y * 3.4 - uTime * 1.1) *
           sin(p.z * 2.9 + uTime * 0.9);
  }

  void main() {
    vNormal = normalize(normalMatrix * normal);
    float disp = waveNoise(position) * (0.045 + uPulse * 0.11);
    vDisplacement = disp;
    vec3 displaced = position + normal * disp;
    vec4 worldPosition = modelMatrix * vec4(displaced, 1.0);
    vWorldPos = worldPosition.xyz;
    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`;

const FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uPrimaryColor;
  uniform vec3 uSecondaryColor;
  uniform float uPulse;
  varying vec3 vNormal;
  varying vec3 vWorldPos;
  varying float vDisplacement;

  void main() {
    vec3 viewDir = normalize(cameraPosition - vWorldPos);
    float fresnel = pow(1.0 - max(dot(normalize(vNormal), viewDir), 0.0), 2.4);
    float coreMix = clamp(vDisplacement * 6.0 + 0.5, 0.0, 1.0);
    vec3 baseCol = mix(uPrimaryColor * 0.25, uSecondaryColor * 0.85, coreMix);
    vec3 rimCol = uPrimaryColor * (0.85 + uPulse * 0.65);
    vec3 color = mix(baseCol, rimCol, fresnel);
    float alpha = clamp(0.28 + fresnel * 0.68 + uPulse * 0.12, 0.22, 0.96);
    gl_FragColor = vec4(color, alpha);
  }
`;

export function VolumetricNucleus({
  phase,
  audioLevel,
  onActivateMic,
  isListening = false,
}: VolumetricNucleusProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const phaseRef = useRef<OrvionPhase>(phase);
  const audioRef = useRef<number>(audioLevel);
  const [webglUnavailable, setWebglUnavailable] = useState(false);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  useEffect(() => {
    audioRef.current = audioLevel;
  }, [audioLevel]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    } catch {
      setWebglUnavailable(true);
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;

    const width = container.clientWidth || 340;
    const height = container.clientHeight || 340;
    renderer.setSize(width, height);
    renderer.domElement.style.display = "block";
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    container.appendChild(renderer.domElement);

    const handleContextLost = (e: Event) => {
      e.preventDefault();
      setWebglUnavailable(true);
    };
    renderer.domElement.addEventListener("webglcontextlost", handleContextLost);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
    camera.position.set(0, 0, 5.2);

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    // 1. Inner Volumetric Shader Core
    const coreGeo = new THREE.IcosahedronGeometry(1.05, 5);
    const cyanColor = new THREE.Color("#38BDF8");
    const amberColor = new THREE.Color("#F59E0B");
    const emeraldColor = new THREE.Color("#22C55E");
    const targetPrimary = new THREE.Color("#38BDF8");
    const currentPrimary = new THREE.Color("#38BDF8");

    const coreMat = new THREE.ShaderMaterial({
      vertexShader: VERTEX_SHADER,
      fragmentShader: FRAGMENT_SHADER,
      uniforms: {
        uTime: { value: 0 },
        uPulse: { value: 0.15 },
        uPrimaryColor: { value: currentPrimary },
        uSecondaryColor: { value: new THREE.Color("#0EA5E9") },
      },
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const coreMesh = new THREE.Mesh(coreGeo, coreMat);
    rootGroup.add(coreMesh);

    // 2. Geodesic Wireframe Lattice
    const latticeGeo = new THREE.IcosahedronGeometry(1.36, 1);
    const latticeEdges = new THREE.EdgesGeometry(latticeGeo);
    const latticeMat = new THREE.LineBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.34,
    });
    const latticeWire = new THREE.LineSegments(latticeEdges, latticeMat);
    rootGroup.add(latticeWire);

    // 3. Precision Aerospace Gimbal Rings
    const ring1Geo = new THREE.TorusGeometry(1.72, 0.012, 12, 120);
    const ring1Mat = new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.45,
    });
    const ring1 = new THREE.Mesh(ring1Geo, ring1Mat);
    ring1.rotation.x = Math.PI * 0.36;
    rootGroup.add(ring1);

    const ring2Geo = new THREE.TorusGeometry(1.96, 0.009, 10, 120);
    const ring2Mat = new THREE.MeshBasicMaterial({
      color: 0x7d8da1,
      transparent: true,
      opacity: 0.32,
    });
    const ring2 = new THREE.Mesh(ring2Geo, ring2Mat);
    ring2.rotation.y = Math.PI * 0.25;
    ring2.rotation.x = -Math.PI * 0.22;
    rootGroup.add(ring2);

    // 4. Instanced Orbital Information Nodes (180 nodes, zero per-frame allocations)
    const NODE_COUNT = 180;
    const nodeGeo = new THREE.SphereGeometry(0.022, 8, 8);
    const nodeMat = new THREE.MeshBasicMaterial({
      color: 0x7dd3fc,
      transparent: true,
      opacity: 0.72,
    });
    const instancedNodes = new THREE.InstancedMesh(nodeGeo, nodeMat, NODE_COUNT);
    const baseDirs: THREE.Vector3[] = [];
    const nodeRadii = new Float32Array(NODE_COUNT);
    const nodeSpeeds = new Float32Array(NODE_COUNT);
    const dummy = new THREE.Object3D();

    for (let i = 0; i < NODE_COUNT; i++) {
      // Fibonacci sphere distribution
      const phi = Math.acos(1 - (2 * (i + 0.5)) / NODE_COUNT);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      const v = new THREE.Vector3(
        Math.sin(phi) * Math.cos(theta),
        Math.sin(phi) * Math.sin(theta),
        Math.cos(phi)
      );
      baseDirs.push(v);
      nodeRadii[i] = 1.55 + (i % 7) * 0.085;
      nodeSpeeds[i] = 0.25 + (i % 5) * 0.09;
    }
    rootGroup.add(instancedNodes);

    // Pointer parallax
    const pointer = { x: 0, y: 0 };
    const onPointerMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      pointer.x = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      pointer.y = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    };
    container.addEventListener("pointermove", onPointerMove);

    // ResizeObserver
    const resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const w = Math.max(entry.contentRect.width, 160);
        const h = Math.max(entry.contentRect.height, 160);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h);
      }
    });
    resizeObserver.observe(container);

    let rafId = 0;
    const clock = new THREE.Clock();
    let smoothedPulse = 0.15;
    let smoothedExpansion = 1.0;

    const updateFrame = () => {
      const elapsed = clock.getElapsedTime();
      const activePhase = phaseRef.current;
      const micAmp = audioRef.current;

      let goalPulse = 0.14;
      let goalExpansion = 1.0;
      let spinMult = 1.0;

      if (activePhase === "listening") {
        goalPulse = 0.3 + micAmp * 0.85;
        goalExpansion = 1.06 + micAmp * 0.2;
        spinMult = 1.4;
        targetPrimary.copy(cyanColor);
      } else if (activePhase === "thinking") {
        goalPulse = 0.42;
        goalExpansion = 0.94;
        spinMult = 2.2;
        targetPrimary.copy(cyanColor);
      } else if (activePhase === "understanding") {
        goalPulse = 0.5;
        goalExpansion = 1.08;
        spinMult = 1.8;
        targetPrimary.copy(cyanColor).lerp(emeraldColor, 0.35);
      } else if (activePhase === "executing") {
        goalPulse = 0.65;
        goalExpansion = 1.15;
        spinMult = 2.8;
        targetPrimary.copy(amberColor);
      } else if (activePhase === "responding") {
        goalPulse = 0.36;
        goalExpansion = 1.04;
        spinMult = 1.3;
        targetPrimary.copy(emeraldColor);
      } else {
        targetPrimary.copy(cyanColor);
      }

      smoothedPulse += (goalPulse - smoothedPulse) * 0.08;
      smoothedExpansion += (goalExpansion - smoothedExpansion) * 0.08;
      currentPrimary.lerp(targetPrimary, 0.06);

      coreMat.uniforms.uTime.value = reducedMotion ? 0.4 : elapsed;
      coreMat.uniforms.uPulse.value = smoothedPulse;
      latticeMat.color.copy(currentPrimary);
      ring1Mat.color.copy(currentPrimary);
      nodeMat.color.copy(currentPrimary);

      if (!reducedMotion) {
        rootGroup.rotation.y += 0.0032 * spinMult;
        rootGroup.rotation.x += (pointer.y * 0.22 - rootGroup.rotation.x) * 0.05;
        rootGroup.rotation.z += (-pointer.x * 0.12 - rootGroup.rotation.z) * 0.05;

        latticeWire.rotation.y -= 0.0022 * spinMult;
        latticeWire.rotation.x += 0.0014 * spinMult;
        ring1.rotation.z += 0.0045 * spinMult;
        ring2.rotation.y -= 0.0035 * spinMult;
      }

      const orbitAngleBase = reducedMotion ? 0.3 : elapsed;
      for (let i = 0; i < NODE_COUNT; i++) {
        const dir = baseDirs[i];
        const r = nodeRadii[i] * smoothedExpansion + Math.sin(orbitAngleBase * nodeSpeeds[i] + i) * 0.04;
        dummy.position.set(dir.x * r, dir.y * r, dir.z * r);
        const s = 0.75 + smoothedPulse * 0.7;
        dummy.scale.set(s, s, s);
        dummy.updateMatrix();
        instancedNodes.setMatrixAt(i, dummy.matrix);
      }
      instancedNodes.instanceMatrix.needsUpdate = true;

      renderer.render(scene, camera);

      if (!reducedMotion) {
        rafId = window.requestAnimationFrame(updateFrame);
      }
    };

    updateFrame();

    return () => {
      window.cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      container.removeEventListener("pointermove", onPointerMove);
      renderer.domElement.removeEventListener("webglcontextlost", handleContextLost);

      coreGeo.dispose();
      coreMat.dispose();
      latticeGeo.dispose();
      latticeEdges.dispose();
      latticeMat.dispose();
      ring1Geo.dispose();
      ring1Mat.dispose();
      ring2Geo.dispose();
      ring2Mat.dispose();
      nodeGeo.dispose();
      nodeMat.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  // Re-render once when phase changes under reduced motion
  const accentBorder =
    phase === "executing"
      ? "border-amber-400/50"
      : phase === "responding"
      ? "border-emerald-400/40"
      : "border-sky-400/30";

  return (
    <div
      className={`relative w-full aspect-square max-w-[330px] mx-auto rounded-2xl border hairline bg-[#090D14]/80 overflow-hidden select-none transition-colors duration-300 ${accentBorder}`}
    >
      {/* Subtle crosshairs */}
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center opacity-25">
        <div className="w-full h-px bg-sky-400/20" />
      </div>
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center opacity-25">
        <div className="h-full w-px bg-sky-400/20" />
      </div>

      {/* Corner telemetry markers */}
      <div className="pointer-events-none absolute top-3 left-3.5 flex items-center gap-2 font-mono text-[10px] tracking-widest uppercase text-slate-400">
        <span
          className={`inline-block w-1.5 h-1.5 rounded-full ${
            phase === "executing"
              ? "bg-amber-400"
              : phase === "idle"
              ? "bg-emerald-400"
              : "bg-sky-400 animate-pulse"
          }`}
        />
        <span>NUCLEUS // {phase}</span>
      </div>
      <div className="pointer-events-none absolute top-3 right-3.5 font-mono text-[10px] tabular-nums text-slate-500">
        180 NODES
      </div>

      {webglUnavailable ? (
        <div className="w-full h-full flex items-center justify-center p-8">
          <svg viewBox="0 0 200 200" className="w-48 h-48 text-sky-400" aria-hidden="true">
            <circle cx="100" cy="100" r="78" fill="none" stroke="currentColor" strokeOpacity="0.25" strokeWidth="1.5" strokeDasharray="6 4" />
            <circle cx="100" cy="100" r="54" fill="none" stroke="currentColor" strokeOpacity="0.55" strokeWidth="1.5" />
            <circle cx="100" cy="100" r="24" fill="currentColor" fillOpacity="0.2" stroke="currentColor" strokeWidth="2" />
          </svg>
        </div>
      ) : (
        <div ref={containerRef} className="w-full h-full" aria-hidden="true" />
      )}

      {onActivateMic && (
        <button
          type="button"
          onClick={onActivateMic}
          title={isListening ? "Stop voice input" : "Activate voice command"}
          className="absolute bottom-3 right-3 px-2.5 py-1 rounded-md border hairline bg-[#0D1117]/90 hover:border-sky-400/60 text-[11px] font-mono tracking-wider uppercase text-slate-300 hover:text-sky-300 transition-colors cursor-pointer"
        >
          {isListening ? "MIC LIVE" : "VOICE READY"}
        </button>
      )}
    </div>
  );
}
