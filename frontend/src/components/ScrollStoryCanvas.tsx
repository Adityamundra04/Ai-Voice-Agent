// ========================================
// VOICEVISION — SCROLL STORY CANVAS
// ========================================

import React, { useRef, useEffect, useLayoutEffect, useMemo, Suspense, Component } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Html } from '@react-three/drei';
import * as THREE from 'three';
import { gsap } from 'gsap';

interface ScrollStoryCanvasProps {
  activeIndex: number;
  beats: Array<{
    target: { shape: 'sphere' | 'torusKnot' | 'box'; scale: number; rotation: [number, number, number] };
  }>;
  reducedMotion: boolean;
}

// ========================================
// Morphing Geometry Component
// ========================================
const MorphingObject = ({ 
  activeIndex, 
  beats, 
  reducedMotion 
}: { 
  activeIndex: number;
  beats: ScrollStoryCanvasProps['beats'];
  reducedMotion: boolean;
}) => {
  const meshRef = useRef<THREE.Mesh>(null);
  const wireframeRef = useRef<THREE.Mesh>(null);
  const particlesRef = useRef<THREE.Points>(null);
  
  const currentBeat = beats[activeIndex];
  const prevBeat = beats[Math.max(0, activeIndex - 1)];
  
  // Morphing state
  const morphRef = useRef({
    progress: 0,
    targetShape: currentBeat.target.shape,
    currentShape: prevBeat?.target.shape || currentBeat.target.shape,
  });

  // Geometries
  const geometries = useMemo(() => ({
    sphere: new THREE.SphereGeometry(1.5, 64, 64),
    torusKnot: new THREE.TorusKnotGeometry(1.2, 0.35, 128, 32, 2, 3),
    box: new THREE.BoxGeometry(2.2, 2.2, 2.2, 8, 8, 8),
  }), []);

  useEffect(() => {
    return () => {
      geometries.sphere.dispose();
      geometries.torusKnot.dispose();
      geometries.box.dispose();
    };
  }, [geometries]);

  const [particlePositions, particleColors, particleSizes] = useMemo(() => {
    return [
      new Float32Array(200 * 3),
      new Float32Array(200 * 3),
      new Float32Array(200),
    ];
  }, []);

  // Colors per shape
  const shapeColors = {
    sphere: new THREE.Color('#FF5C39'),
    torusKnot: new THREE.Color('#2B6BFF'),
    box: new THREE.Color('#C6FF3D'),
  };

  // Morph animation
  useFrame((_, delta) => {
    if (reducedMotion) return;
    
    const target = currentBeat.target;
    const mesh = meshRef.current;
    const wire = wireframeRef.current;
    const particles = particlesRef.current;
    
    if (!mesh) return;

    // Animate morph progress
    morphRef.current.progress += delta * 2;
    morphRef.current.progress = Math.min(1, morphRef.current.progress);
    
    // Smooth scale transition
    const targetScale = target.scale;
    mesh.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), delta * 3);
    wire?.scale.lerp(new THREE.Vector3(targetScale * 1.02, targetScale * 1.02, targetScale * 1.02), delta * 3);
    
    // Smooth rotation transition
    mesh.rotation.x = THREE.MathUtils.lerp(mesh.rotation.x, target.rotation[0], delta * 2);
    mesh.rotation.y = THREE.MathUtils.lerp(mesh.rotation.y, target.rotation[1], delta * 2);
    mesh.rotation.z = THREE.MathUtils.lerp(mesh.rotation.z, target.rotation[2], delta * 2);
    if (wire) {
      wire.rotation.x = THREE.MathUtils.lerp(wire.rotation.x, target.rotation[0], delta * 2);
      wire.rotation.y = THREE.MathUtils.lerp(wire.rotation.y, target.rotation[1], delta * 2);
      wire.rotation.z = THREE.MathUtils.lerp(wire.rotation.z, target.rotation[2], delta * 2);
    }
    
    // Idle animation when not morphing
    if (morphRef.current.progress >= 1) {
      mesh.rotation.y += delta * 0.15;
      mesh.rotation.x += delta * 0.08;
      if (wireframeRef.current) {
        wireframeRef.current.rotation.y += delta * 0.15;
        wireframeRef.current.rotation.x += delta * 0.08;
        
        // Subtle float
        wireframeRef.current.position.y = Math.sin(performance.now() * 0.001) * 0.1;
      }
      mesh.position.y = Math.sin(performance.now() * 0.001) * 0.1;
    }
  });

  // Handle shape change
  useEffect(() => {
    if (!meshRef.current || !wireframeRef.current) return;
    
    const mesh = meshRef.current;
    const wire = wireframeRef.current;
    const newShape = currentBeat.target.shape;
    const oldShape = morphRef.current.currentShape;
    
    if (newShape === oldShape) return;
    
    morphRef.current.currentShape = newShape;
    morphRef.current.progress = 0;
    
    // Animate geometry morph
    const oldGeom = geometries[oldShape];
    const newGeom = geometries[newShape];
    const newColor = shapeColors[newShape];
    
    // Morph attributes
    const posAttr = mesh.geometry.attributes.position;
    const newPosAttr = newGeom.attributes.position;
    
    if (posAttr.count === newPosAttr.count) {
      gsap.to(posAttr.array, {
        duration: 1,
        ease: 'power3.inOut',
        onUpdate: () => {
          const t = morphRef.current.progress;
          for (let i = 0; i < posAttr.count; i++) {
            const i3 = i * 3;
            posAttr.array[i3] = THREE.MathUtils.lerp(posAttr.array[i3], newPosAttr.array[i3], t);
            posAttr.array[i3 + 1] = THREE.MathUtils.lerp(posAttr.array[i3 + 1], newPosAttr.array[i3 + 1], t);
            posAttr.array[i3 + 2] = THREE.MathUtils.lerp(posAttr.array[i3 + 2], newPosAttr.array[i3 + 2], t);
          }
          posAttr.needsUpdate = true;
          mesh.geometry.computeVertexNormals();
        },
        onComplete: () => {
          mesh.geometry.dispose();
          mesh.geometry = newGeom.clone();
        },
      });
      
      // Wireframe morph
      if (wire.geometry.attributes.position.count === newPosAttr.count) {
        const wirePosAttr = wire.geometry.attributes.position;
        gsap.to(wirePosAttr.array, {
          duration: 1,
          ease: 'power3.inOut',
          onUpdate: () => {
            const t = morphRef.current.progress;
            for (let i = 0; i < wirePosAttr.count; i++) {
              const i3 = i * 3;
              wirePosAttr.array[i3] = THREE.MathUtils.lerp(wirePosAttr.array[i3], newPosAttr.array[i3], t);
              wirePosAttr.array[i3 + 1] = THREE.MathUtils.lerp(wirePosAttr.array[i3 + 1], newPosAttr.array[i3 + 1], t);
              wirePosAttr.array[i3 + 2] = THREE.MathUtils.lerp(wirePosAttr.array[i3 + 2], newPosAttr.array[i3 + 2], t);
            }
            wirePosAttr.needsUpdate = true;
            wire.geometry.computeVertexNormals();
          },
          onComplete: () => {
            wire.geometry.dispose();
            wire.geometry = new THREE.WireframeGeometry(newGeom.clone());
          },
        });
      }
      
      // Color transition
      gsap.to(mesh.material.color, {
        r: newColor.r,
        g: newColor.g,
        b: newColor.b,
        duration: 1,
        ease: 'power3.inOut',
      });
      
      if (wire.material.color) {
        gsap.to(wire.material.color, {
          r: newColor.r,
          g: newColor.g,
          b: newColor.b,
          duration: 1,
          ease: 'power3.inOut',
        });
      }
    }
  }, [activeIndex, currentBeat.target.shape, geometries, shapeColors]);

  // Particle system - use useLayoutEffect to ensure DOM/refs are ready
  useLayoutEffect(() => {
    if (!particlesRef.current) return;
    const particles = particlesRef.current;
    const geometry = particles.geometry as THREE.BufferGeometry;
    
    // Ensure attributes exist and have arrays
    const posAttr = geometry.getAttribute('position');
    const colorAttr = geometry.getAttribute('color');
    const sizeAttr = geometry.getAttribute('size');
    
    if (!posAttr || !colorAttr || !sizeAttr) return;
    
    const positions = posAttr.array as Float32Array;
    const colors = colorAttr.array as Float32Array;
    const sizes = sizeAttr.array as Float32Array;
    const count = 200;
    
    // Ensure arrays exist and have correct length
    if (!positions || positions.length < count * 3) return;
    if (!colors || colors.length < count * 3) return;
    if (!sizes || sizes.length < count) return;
    
    for (let i = 0; i < count; i++) {
      const radius = 2.5 + Math.random() * 1.5;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      
      positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
      positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta);
      positions[i * 3 + 2] = radius * Math.cos(phi);
      
      const color = new THREE.Color().setHSL(
        currentBeat.target.shape === 'sphere' ? 0.03 : 
        currentBeat.target.shape === 'torusKnot' ? 0.58 : 0.25,
        0.8, 0.6
      );
      colors[i * 3] = color.r;
      colors[i * 3 + 1] = color.g;
      colors[i * 3 + 2] = color.b;
      
      sizes[i] = 0.015 + Math.random() * 0.025;
    }
    
    posAttr.needsUpdate = true;
    colorAttr.needsUpdate = true;
    sizeAttr.needsUpdate = true;
  }, [activeIndex, currentBeat.target.shape]);

  return (
    <group>
      {/* Main morphing mesh */}
      <mesh 
        ref={meshRef} 
        castShadow 
        receiveShadow
      >
        <sphereGeometry args={[1.5, 64, 64]} />
        <meshPhysicalMaterial
          color="#FF5C39"
          roughness={0.2}
          metalness={0.1}
          clearcoat={1}
          clearcoatRoughness={0.1}
          iridescence={0.6}
          iridescenceIOR={1.3}
          iridescenceThicknessRange={[100, 400]}
          envMapIntensity={1.5}
          transparent
          opacity={0.95}
          transmission={0.3}
          thickness={1}
          chromaticAberration={0.15}
        />
      </mesh>

      {/* Wireframe overlay */}
      <mesh ref={wireframeRef} renderOrder={1}>
        <wireframeGeometry>
          <sphereGeometry args={[1.5, 64, 64]} />
        </wireframeGeometry>
        <meshBasicMaterial
          color="#FF5C39"
          transparent
          opacity={0.3}
          linewidth={1}
        />
      </mesh>

      {/* Particle aura */}
      <points ref={particlesRef}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            count={200}
            itemSize={3}
            args={[particlePositions, 3]}
          />
          <bufferAttribute
            attach="attributes-color"
            count={200}
            itemSize={3}
            args={[particleColors, 3]}
          />
          <bufferAttribute
            attach="attributes-size"
            count={200}
            itemSize={1}
            args={[particleSizes, 1]}
          />
        </bufferGeometry>
        <pointsMaterial
          vertexColors
          transparent
          opacity={0.6}
          sizeAttenuation
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </points>
    </group>
  );
};

// ========================================
// Canvas Component
// ========================================
export const ScrollStoryCanvas = ({ activeIndex, beats, reducedMotion }: ScrollStoryCanvasProps) => {
  return (
    <Suspense fallback={<div className="story-canvas-placeholder" aria-hidden="true" />}>
      <CanvasErrorBoundary fallback={<CanvasErrorFallback />}>
        <Canvas
          camera={{ position: [0, 0, 5.5], fov: 30 }}
          gl={{ 
            antialias: true, 
            alpha: true, 
            preserveDrawingBuffer: false,
            powerPreference: 'high-performance',
          }}
          dpr={[1, 1.5]}
          onCreated={({ gl }) => {
            const canvas = gl.domElement;
            const handleContextLost = (e: Event) => {
              e.preventDefault();
              console.warn('WebGL context lost on ScrollStoryCanvas. Preventing default for recovery.');
            };
            canvas.addEventListener('webglcontextlost', handleContextLost, false);
          }}
          style={{ width: '100%', height: '100%', display: 'block' }}
        >
          {/* Custom lighting only - no external HDR files to avoid CORS issues */}
          <ambientLight intensity={0.4} color="#FFF8E7" />
          
          {/* Warm key light */}
          <directionalLight
            position={[4, 8, 6]}
            intensity={2}
            color="#FFF8E7"
            castShadow
            shadow-mapSize-width={1024}
            shadow-mapSize-height={1024}
            shadow-camera-far={15}
            shadow-camera-left={-6}
            shadow-camera-right={6}
            shadow-camera-top={6}
            shadow-camera-bottom={-6}
          />
          <directionalLight position={[-4, 4, -6]} intensity={1.2} color="#B08CFF" />
          <directionalLight position={[0, -6, 0]} intensity={0.6} color="#FFFCF7" />
          
          <MorphingObject 
            activeIndex={activeIndex} 
            beats={beats} 
            reducedMotion={reducedMotion} 
          />
          
          {/* Floor shadow catcher */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -2.8, 0]} receiveShadow>
            <planeGeometry args={[10, 10]} />
            <shadowMaterial opacity={0.15} />
          </mesh>
        </Canvas>
      </CanvasErrorBoundary>
    </Suspense>
  );
};

// Error Boundary for ScrollStoryCanvas
class CanvasErrorBoundary extends React.Component<
  { children: React.ReactNode; fallback?: React.ReactNode },
  { hasError: boolean; error: Error | null }
> {
  state = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error('ScrollStoryCanvas error:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }
      return (
        <div className="canvas-error-fallback" role="alert">
          <p>3D visualization unavailable</p>
          <button onClick={() => this.setState({ hasError: false, error: null })}>
            Retry
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const CanvasErrorFallback = () => (
  <div className="story-canvas-placeholder" aria-hidden="true">
    <div className="placeholder-content">
      <svg viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
        <path d="M20 7l-7-7-7 7" strokeLinecap="round" strokeLinejoin="round"/>
        <path d="M4 18v-2a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v2" strokeLinecap="round" strokeLinejoin="round"/>
      </svg>
      <p className="placeholder-text">3D visualization unavailable</p>
      <p className="placeholder-hint">Check your connection or try again later</p>
    </div>
  </div>
);

export default ScrollStoryCanvas;