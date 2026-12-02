// ========================================
// VOICEVISION — 3D HERO SCENE
// ========================================

import React, { useRef, useEffect, useState, useMemo, Suspense, Component, ReactNode } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { MeshTransmissionMaterial } from '@react-three/drei';
import * as THREE from 'three';
import gsap from 'gsap';

// ========================================
// Custom Shaders
// ========================================
export const vertexWobble = `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vPosition;
  uniform float uTime;
  
  // Simplex 3D noise
  vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 permute(vec4 x) { return mod289(((x * 34.0) + 1.0) * x); }
  vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }
  
  float snoise(vec3 v) {
    const vec2 C = vec2(1.0/6.0, 1.0/3.0);
    const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
    
    vec3 i  = floor(v + dot(v, C.yyy));
    vec3 x0 = v - i + dot(i, C.xxx);
    
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    
    vec3 x1 = x0 - i1 + C.xxx;
    vec3 x2 = x0 - i2 + C.yyy;
    vec3 x3 = x0 - D.yyy;
    
    i = mod289(i);
    vec4 p = permute(permute(permute(
      i.z + vec4(0.0, i1.z, i2.z, 1.0))
      + i.y + vec4(0.0, i1.y, i2.y, 1.0))
      + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    
    float n_ = 1.0/7.0;
    vec3 ns = n_ * D.wyz - D.xzx;
    
    vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
    
    vec4 x_ = floor(j * ns.z);
    vec4 y_ = floor(j - 7.0 * x_);
    
    vec4 x = x_ * ns.x + ns.yyyy;
    vec4 y = y_ * ns.x + ns.yyyy;
    vec4 h = 1.0 - abs(x) - abs(y);
    
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    
    vec4 s0 = floor(b0) * 2.0 + 1.0;
    vec4 s1 = floor(b1) * 2.0 + 1.0;
    
    vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
    
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    
    vec4 norm = taylorInvSqrt(vec4(dot(p0,p0), dot(p1,p1), dot(p2,p2), dot(p3,p3)));
    p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
    
    vec4 m = max(0.6 - vec4(dot(x0,x0), dot(x1,x1), dot(x2,x2), dot(x3,x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m*m, vec4(dot(p0,x0), dot(p1,x1), dot(p2,x2), dot(p3,x3)));
  }
  
  void main() {
    vUv = uv;
    vNormal = normalize(normalMatrix * normal);
    vPosition = position;
    
    // Wobble displacement
    float noise = snoise(position * 0.5 + uTime * 0.3) * 0.02;
    vec3 displaced = position + normal * noise;
    
    gl_Position = projectionMatrix * modelViewMatrix * vec4(displaced, 1.0);
  }
`;

export const fragmentWobble = `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vPosition;
  uniform float uTime;
  
  void main() {
    // Iridescent color shift
    float iridescence = sin(vPosition.y * 3.0 + uTime) * 0.5 + 0.5;
    vec3 color1 = vec3(0.95, 0.36, 0.22); // coral
    vec3 color2 = vec3(0.78, 0.55, 1.0);  // lav
    vec3 baseColor = mix(color1, color2, iridescence);
    
    // Fresnel
    float fresnel = pow(1.0 - abs(dot(vNormal, vec3(0.0, 0.0, 1.0))), 2.0);
    
    gl_FragColor = vec4(baseColor + vec3(fresnel * 0.3), 0.9);
  }
`;

// ========================================
// Distorted Sphere (Transmission)
// ========================================
export interface DistortedSphereProps {
  position?: [number, number, number];
  scale?: number;
}

export const DistortedSphere = React.forwardRef<THREE.Mesh, DistortedSphereProps>(
  ({ position = [0, 0, 0], scale = 1 }, ref) => {
    const meshRef = useRef<THREE.Mesh>(null);
    const timeRef = useRef(0);

    React.useImperativeHandle(ref, () => meshRef.current as THREE.Mesh);

    useFrame((_, delta) => {
      timeRef.current += delta;
      if (meshRef.current) {
        meshRef.current.rotation.y += delta * 0.05;
        meshRef.current.rotation.x += delta * 0.02;
        // Float
        meshRef.current.position.y = position[1] + Math.sin(timeRef.current * 0.7) * 0.15;
      }
    });

    return (
      <mesh
        ref={meshRef}
        position={position}
        scale={scale}
        castShadow
        receiveShadow
      >
        <sphereGeometry args={[1.2, 64, 64]} />
        <MeshTransmissionMaterial
          transmission={1}
          thickness={1.5}
          roughness={0.1}
          metalness={0.0}
          ior={1.5}
          chromaticAberration={0.3}
          clearcoat={1}
          clearcoatRoughness={0.1}
          iridescence={1}
          iridescenceIOR={1.3}
          iridescenceThicknessRange={[100, 400]}
          envMapIntensity={1.5}
          resolution={512}
          samples={6}
        />
      </mesh>
    );
  }
);
DistortedSphere.displayName = 'DistortedSphere';

// ========================================
// Coral Torus Knot
// ========================================
export interface TorusKnotProps {
  position?: [number, number, number];
  scale?: number;
}

export const CoralTorusKnot = React.forwardRef<THREE.Mesh, TorusKnotProps>(
  ({ position = [0, 0, 0], scale = 1 }, ref) => {
    const meshRef = useRef<THREE.Mesh>(null);
    const timeRef = useRef(0);

    React.useImperativeHandle(ref, () => meshRef.current as THREE.Mesh);

    useFrame((_, delta) => {
      timeRef.current += delta;
      if (meshRef.current) {
        meshRef.current.rotation.x += delta * 0.08;
        meshRef.current.rotation.y += delta * 0.05;
        meshRef.current.rotation.z += delta * 0.03;
        meshRef.current.position.y = position[1] + Math.sin(timeRef.current * 0.9) * 0.2;
      }
    });

    return (
      <mesh
        ref={meshRef}
        position={position}
        scale={scale}
        castShadow
        receiveShadow
      >
        <torusKnotGeometry args={[0.7, 0.2, 128, 32, 2, 3]} />
        <meshPhysicalMaterial
          color="#FF5C39"
          roughness={0.3}
          metalness={0.1}
          clearcoat={0.5}
          clearcoatRoughness={0.2}
          iridescence={0.5}
          iridescenceIOR={1.2}
          iridescenceThicknessRange={[50, 300]}
          envMapIntensity={1.2}
        />
      </mesh>
    );
  }
);
CoralTorusKnot.displayName = 'CoralTorusKnot';

// ========================================
// Lime Rounded Cube
// ========================================
export interface RoundedCubeProps {
  position?: [number, number, number];
  scale?: number;
}

export const RoundedCube = React.forwardRef<THREE.Mesh, RoundedCubeProps>(
  ({ position = [0, 0, 0], scale = 1 }, ref) => {
    const meshRef = useRef<THREE.Mesh>(null);
    const timeRef = useRef(0);

    React.useImperativeHandle(ref, () => meshRef.current as THREE.Mesh);

    useFrame((_, delta) => {
      timeRef.current += delta;
      if (meshRef.current) {
        meshRef.current.rotation.y += delta * 0.06;
        meshRef.current.rotation.x += delta * 0.04;
        meshRef.current.position.y = position[1] + Math.cos(timeRef.current * 0.8) * 0.18;
      }
    });

    // Create rounded box geometry efficiently with useMemo and dispose on unmount
    const geometry = useMemo(() => {
      const box = new THREE.BoxGeometry(1, 1, 1, 8, 8, 8);
      const positions = box.attributes.position;
      const newPositions = new Float32Array(positions.count * 3);
      
      for (let i = 0; i < positions.count; i++) {
        const x = positions.getX(i);
        const y = positions.getY(i);
        const z = positions.getZ(i);
        
        // Round corners
        const maxAbs = Math.max(Math.abs(x), Math.abs(y), Math.abs(z));
        const rounded = maxAbs > 0.4 ? 0.4 / maxAbs : 1;
        
        newPositions[i * 3] = x * rounded;
        newPositions[i * 3 + 1] = y * rounded;
        newPositions[i * 3 + 2] = z * rounded;
      }
      
      box.setAttribute('position', new THREE.BufferAttribute(newPositions, 3));
      box.computeVertexNormals();
      return box;
    }, []);

    useEffect(() => {
      return () => {
        geometry.dispose();
      };
    }, [geometry]);

    return (
      <mesh
        ref={meshRef}
        position={position}
        scale={scale}
        castShadow
        receiveShadow
      >
        <primitive object={geometry} attach="geometry" />
        <meshPhysicalMaterial
          color="#C6FF3D"
          roughness={0.25}
          metalness={0.05}
          clearcoat={0.8}
          clearcoatRoughness={0.1}
          iridescence={0.4}
          iridescenceIOR={1.15}
          iridescenceThicknessRange={[80, 250]}
          envMapIntensity={1.3}
        />
      </mesh>
    );
  }
);
RoundedCube.displayName = 'RoundedCube';

// ========================================
// Particle Points - Fixed initialization
// ========================================
interface ParticlePointsProps {
  count?: number;
  radius?: number;
}

const ParticlePoints = ({ count = 300, radius = 4.5 }: ParticlePointsProps) => {
  const pointsRef = useRef<THREE.Points>(null);
  const timeRef = useRef(0);
  const isMobile = typeof window !== 'undefined' && window.innerWidth < 768;
  const actualCount = isMobile ? 100 : count;

  // Initialize attribute arrays deterministically and reuse memory
  const [positions, colors, sizes, phases] = useMemo(() => {
    const pos = new Float32Array(actualCount * 3);
    const col = new Float32Array(actualCount * 3);
    const sz = new Float32Array(actualCount);
    const ph = new Float32Array(actualCount);

    const tempColor = new THREE.Color();
    for (let i = 0; i < actualCount; i++) {
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      const r = radius * (0.3 + Math.random() * 0.7);

      pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      pos[i * 3 + 2] = r * Math.cos(phi);

      tempColor.setHSL(0.55 + Math.random() * 0.15, 0.8, 0.6);
      col[i * 3] = tempColor.r;
      col[i * 3 + 1] = tempColor.g;
      col[i * 3 + 2] = tempColor.b;

      sz[i] = 0.02 + Math.random() * 0.03;
      ph[i] = Math.random() * Math.PI * 2;
    }

    return [pos, col, sz, ph];
  }, [actualCount, radius]);

  useFrame((_, delta) => {
    if (!pointsRef.current) return;

    timeRef.current += delta;
    const points = pointsRef.current;
    const geometry = points.geometry as THREE.BufferGeometry;
    const posAttr = geometry.getAttribute('position') as THREE.BufferAttribute | undefined;
    const sizeAttr = geometry.getAttribute('size') as THREE.BufferAttribute | undefined;

    if (!posAttr || !sizeAttr) return;

    const posArray = posAttr.array as Float32Array;
    const sizeArray = sizeAttr.array as Float32Array;

    for (let i = 0; i < actualCount; i++) {
      const phase = phases[i];
      const t = timeRef.current + phase;

      const x = posArray[i * 3];
      const y = posArray[i * 3 + 1];
      const z = posArray[i * 3 + 2];
      const r = Math.sqrt(x * x + y * y + z * z);

      if (r > 0.001) {
        const currentTheta = Math.atan2(y, x);
        const currentPhi = Math.acos(Math.max(-1, Math.min(1, z / r)));

        const newTheta = currentTheta + delta * 0.15 * (1 + Math.sin(phase) * 0.5);
        const newPhi = currentPhi + Math.sin(t * 0.5) * 0.02;

        posArray[i * 3] = r * Math.sin(newPhi) * Math.cos(newTheta);
        posArray[i * 3 + 1] = r * Math.sin(newPhi) * Math.sin(newTheta);
        posArray[i * 3 + 2] = r * Math.cos(newPhi);
      }

      sizeArray[i] = (0.02 + Math.random() * 0.03) * (1 + Math.sin(t * 2) * 0.2);
    }

    posAttr.needsUpdate = true;
    sizeAttr.needsUpdate = true;

    // Rotate whole cloud
    points.rotation.y += delta * 0.02;
    points.rotation.x += delta * 0.01;
  });

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute
          attach="attributes-position"
          count={actualCount}
          itemSize={3}
          args={[positions, 3]}
        />
        <bufferAttribute
          attach="attributes-color"
          count={actualCount}
          itemSize={3}
          args={[colors, 3]}
        />
        <bufferAttribute
          attach="attributes-size"
          count={actualCount}
          itemSize={1}
          args={[sizes, 1]}
        />
      </bufferGeometry>
      <pointsMaterial
        vertexColors
        transparent
        opacity={0.8}
        sizeAttenuation
        blending={THREE.AdditiveBlending}
        depthWrite={false}
      />
    </points>
  );
};

// ========================================
// Pulse Controller (triggers periodic pulses)
// ========================================
interface PulseControllerProps {
  targets: React.RefObject<THREE.Mesh>[];
  interval?: number;
}

const PulseController = ({ 
  targets, 
  interval = 6 
}: PulseControllerProps) => {
  const timeRef = useRef(0);
  const lastPulseRef = useRef(0);

  useFrame((_, delta) => {
    timeRef.current += delta;
    
    if (timeRef.current - lastPulseRef.current >= interval) {
      lastPulseRef.current = timeRef.current;
      
      // Pick random valid target
      const validTargets = targets.filter(t => t.current !== null);
      if (validTargets.length > 0) {
        const target = validTargets[Math.floor(Math.random() * validTargets.length)];
        if (target.current) {
          const baseScale = target.current.scale.x;
          gsap.fromTo(
            target.current.scale,
            { x: baseScale, y: baseScale, z: baseScale },
            { 
              x: baseScale * 1.15, 
              y: baseScale * 1.15, 
              z: baseScale * 1.15, 
              duration: 0.6, 
              ease: 'elastic.out(1, 0.5)',
              yoyo: true,
              repeat: 1,
            }
          );
        }
      }
    }
  });
  
  return null;
};

// ========================================
// Hero 3D Scene Component
// ========================================
interface Hero3DSceneProps {
  className?: string;
  mousePos?: { x: number; y: number };
}

export const Hero3DScene = ({ mousePos }: Hero3DSceneProps) => {
  const sphereRef = useRef<THREE.Mesh>(null);
  const torusRef = useRef<THREE.Mesh>(null);
  const cubeRef = useRef<THREE.Mesh>(null);
  const groupRef = useRef<THREE.Group>(null);
  const timeRef = useRef(0);

  // Mouse parallax - uses state.pointer or mousePos prop
  useFrame((state, delta) => {
    timeRef.current += delta;
    
    if (groupRef.current) {
      // Lerp group position to mouse/pointer
      const targetX = (mousePos?.x ?? state.pointer.x) * 0.8;
      const targetY = (- (mousePos?.y ?? state.pointer.y)) * 0.6;
      
      groupRef.current.position.x += (targetX - groupRef.current.position.x) * 0.05;
      groupRef.current.position.y += (targetY - groupRef.current.position.y) * 0.05;
    }
  });

  return (
    <group ref={groupRef}>
      {/* Custom lighting only - no external HDR files to avoid CORS issues */}
      {/* Ambient fill light */}
      <ambientLight intensity={0.4} color="#FFF8E7" />
      
      {/* Warm key light */}
      <directionalLight
        position={[5, 10, 7]}
        intensity={2.5}
        color="#FFF8E7"
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
        shadow-camera-far={20}
        shadow-camera-left={-8}
        shadow-camera-right={8}
        shadow-camera-top={8}
        shadow-camera-bottom={-8}
        shadow-normalBias={0.02}
      />
      
      {/* Cool rim light */}
      <directionalLight
        position={[-5, 5, -8]}
        intensity={1.5}
        color="#B08CFF"
        castShadow={false}
      />
      
      {/* Fill light */}
      <directionalLight
        position={[0, -8, 0]}
        intensity={0.8}
        color="#FFFCF7"
      />

      {/* Main objects */}
      <DistortedSphere ref={sphereRef} position={[0, 0.2, 0]} scale={1} />
      <CoralTorusKnot ref={torusRef} position={[-2.2, -0.2, -1]} scale={1.1} />
      <RoundedCube ref={cubeRef} position={[2.5, -0.1, 0.5]} scale={0.9} />
      
      {/* Particle cloud */}
      <ParticlePoints count={300} radius={4.5} />
      
      {/* Pulse controller */}
      <PulseController targets={[sphereRef, torusRef, cubeRef]} interval={6} />
    </group>
  );
};

// ========================================
// Hero Canvas Wrapper
// ========================================
interface HeroCanvasProps {
  className?: string;
  mousePos?: { x: number; y: number };
}

export const HeroCanvas = ({ className = '', mousePos }: HeroCanvasProps) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isVisible, setIsVisible] = useState(true);

  // IntersectionObserver pauses rendering when off-screen without unmounting WebGL context
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsVisible(entry.isIntersecting);
      },
      { rootMargin: '100px', threshold: 0.01 }
    );
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  return (
    <div 
      ref={containerRef} 
      className={className} 
      style={{ width: '100%', height: '100%', position: 'relative', background: 'var(--bg)' }}
    >
      <Canvas
        frameloop={isVisible ? 'always' : 'never'}
        camera={{ position: [0, 0, 6], fov: 35 }}
        gl={{ 
          antialias: true, 
          alpha: true, 
          preserveDrawingBuffer: false,
          powerPreference: 'high-performance',
          failIfMajorPerformanceCaveat: false,
        }}
        dpr={[1, 1.5]}
        onCreated={({ gl }) => {
          const canvas = gl.domElement;
          const handleContextLost = (e: Event) => {
            e.preventDefault();
            console.warn('WebGL context lost on HeroCanvas. Preventing default to allow recovery.');
          };
          const handleContextRestored = () => {
            console.info('WebGL context successfully restored on HeroCanvas.');
          };
          canvas.addEventListener('webglcontextlost', handleContextLost, false);
          canvas.addEventListener('webglcontextrestored', handleContextRestored, false);
        }}
        style={{ 
          width: '100%', 
          height: '100%', 
          display: 'block',
          outline: 'none',
        }}
      >
        <Hero3DScene mousePos={mousePos} />
      </Canvas>
    </div>
  );
};

// ========================================
// Hero Canvas with Suspense Fallback
// ========================================
export const HeroCanvasSuspense = ({ 
  className = '', 
  mousePos,
  fallback = null 
}: { 
  className?: string; 
  mousePos?: { x: number; y: number };
  fallback?: React.ReactNode;
}) => {
  return (
    <Suspense fallback={fallback || <div className={className} style={{ aspectRatio: '1/1', background: 'var(--bg)' }} />}>
      <HeroCanvas className={className} mousePos={mousePos} />
    </Suspense>
  );
};

export default HeroCanvas;