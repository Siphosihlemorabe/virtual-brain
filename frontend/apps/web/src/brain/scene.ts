import type { BrainNode, BrainSummary } from "@vb/api-client";
import * as THREE from "three";

import { AMBER, colourFor, edgesFor, glowFor, GREY, layout, motionFor, outline } from "./encoding";

// Draws the 3D brain (F14) from the encoding functions; nothing here decides what anything means.
// Returns a clean-up function. Throws if WebGL isn't available, so the caller can show the list alone.
export function drawBrain(
  mount: HTMLElement,
  summary: BrainSummary,
  reducedMotion: boolean,
  onSelect: (node: BrainNode) => void,
): () => void {
  const width = mount.clientWidth || 480;
  const height = 320;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setSize(width, height);
  mount.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
  camera.position.set(0, 0.4, 4.2);
  scene.add(new THREE.AmbientLight(0xffffff, 0.6));
  const light = new THREE.DirectionalLight(0xffffff, 0.8);
  light.position.set(2, 3, 4);
  scene.add(light);

  const brain = new THREE.Group();
  scene.add(brain);

  // The outline: a faint point cloud, procedural (no third-party model).
  const shell = new THREE.BufferGeometry().setFromPoints(outline(900).map(([x, y, z]) => new THREE.Vector3(x, y, z)));
  brain.add(
    new THREE.Points(shell, new THREE.PointsMaterial({ color: GREY, size: 0.015, transparent: true, opacity: 0.4 })),
  );

  // One sphere per concept: colour = mastery, glow = recall today, ring = overconfident.
  const positions = layout(summary.concepts.length);
  const meshes: THREE.Mesh[] = [];
  const byId = new Map<string, THREE.Vector3>();
  summary.concepts.forEach((node, i) => {
    const [x, y, z] = positions[i]!;
    const colour = new THREE.Color(colourFor(node.p_mastery));
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(0.07, 16, 16),
      new THREE.MeshStandardMaterial({
        color: colour,
        emissive: colour,
        emissiveIntensity: glowFor(node.retrievability),
      }),
    );
    mesh.position.set(x, y, z);
    mesh.userData = { node };
    brain.add(mesh);
    meshes.push(mesh);
    byId.set(node.id, mesh.position);
    if (node.overconfident) {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(0.11, 0.012, 8, 24),
        new THREE.MeshBasicMaterial({ color: AMBER }),
      );
      ring.position.copy(mesh.position);
      brain.add(ring);
    }
  });

  // Lines: prerequisites solid, confusions dashed amber.
  for (const edge of edgesFor(summary.prerequisites, summary.confusions)) {
    const from = byId.get(edge.from);
    const to = byId.get(edge.to);
    if (!from || !to) continue;
    const geometry = new THREE.BufferGeometry().setFromPoints([from, to]);
    const material = edge.dashed
      ? new THREE.LineDashedMaterial({ color: edge.colour, dashSize: 0.05, gapSize: 0.04 })
      : new THREE.LineBasicMaterial({ color: edge.colour, transparent: true, opacity: 0.6 });
    const line = new THREE.Line(geometry, material);
    if (edge.dashed) line.computeLineDistances();
    brain.add(line);
  }

  // Click: the same information as the list.
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  function onClick(event: MouseEvent) {
    const box = renderer.domElement.getBoundingClientRect();
    pointer.set(((event.clientX - box.left) / box.width) * 2 - 1, -((event.clientY - box.top) / box.height) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const [hit] = raycaster.intersectObjects(meshes);
    if (hit) onSelect(hit.object.userData.node as BrainNode);
  }
  renderer.domElement.addEventListener("click", onClick);

  // Motion: slow rotation, and a pulse on due concepts; none with reduced motion.
  const motion = motionFor(reducedMotion);
  let frame = 0;
  const clock = new THREE.Clock();
  function render() {
    const t = clock.getElapsedTime();
    if (motion.rotate) brain.rotation.y = t * 0.15;
    meshes.forEach((mesh) => {
      const node = mesh.userData.node as BrainNode;
      mesh.scale.setScalar(motion.pulse && node.due ? 1 + 0.25 * Math.sin(t * 3) : 1);
    });
    renderer.render(scene, camera);
    if (motion.rotate || motion.pulse) frame = requestAnimationFrame(render);
  }
  render();

  return () => {
    cancelAnimationFrame(frame);
    renderer.domElement.removeEventListener("click", onClick);
    renderer.dispose();
    renderer.domElement.remove();
  };
}
