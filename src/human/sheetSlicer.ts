import { SlotId } from '../components/HumanFromImagesPanel';

export interface SlicedSheetResult {
  images: Record<SlotId, HTMLImageElement | null>;
  names: Record<SlotId, string | null>;
  isAllInOne: boolean;
  /** Número de vistas (columnas) encontradas en la hoja: 2, 3, 4 o 5. */
  columns: number;
}

/** Orden de las columnas de la hoja según cuántas vistas tenga. */
const COLUMN_LAYOUTS: Record<number, SlotId[]> = {
  2: ['front', 'back'],
  3: ['front', 'side', 'back'],
  4: ['front', 'sideLeft', 'side', 'back'],
  // 5 columnas: la quinta es la VISTA SUPERIOR (cenital), el tercer plano ortográfico.
  5: ['front', 'sideLeft', 'side', 'back', 'top'],
};

const LAYER_OF: Partial<Record<SlotId, SlotId>> = {
  front: 'frontLayer',
  back: 'backLayer',
  side: 'sideLayer',
  sideLeft: 'sideLeftLayer',
  top: 'topLayer',
};

const SLOT_FILE_SUFFIX: Partial<Record<SlotId, string>> = {
  front: 'frente',
  back: 'espalda',
  side: 'perfil_der',
  sideLeft: 'perfil_izq',
  top: 'cenital',
  frontLayer: 'capas_frente',
  backLayer: 'capas_espalda',
  sideLayer: 'capas_perfil_der',
  sideLeftLayer: 'capas_perfil_izq',
  topLayer: 'capas_cenital',
};

function emptySlots<T>(): Record<SlotId, T | null> {
  return {
    front: null,
    back: null,
    side: null,
    sideLeft: null,
    top: null,
    frontLayer: null,
    backLayer: null,
    sideLayer: null,
    sideLeftLayer: null,
    topLayer: null,
  };
}

/**
 * Creates an HTMLImageElement from a canvas or Data URL.
 */
function imgFromDataUrl(dataUrl: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('No se pudo decodificar la subimagen'));
    img.src = dataUrl;
  });
}

/**
 * Finds the column index in [x0 .. x1] with the lowest foreground density,
 * preferring the center of any flat valley (e.g. white space between figures).
 */
function findBestValley(counts: Float32Array, x0: number, x1: number): number {
  let minVal = Infinity;
  for (let x = x0; x <= x1; x++) {
    if (counts[x] < minVal) minVal = counts[x];
  }
  const tol = minVal + Math.max(1, minVal * 0.15);
  let bestStart = x0;
  let bestLen = 0;
  let curStart = -1;
  for (let x = x0; x <= x1; x++) {
    if (counts[x] <= tol) {
      if (curStart < 0) curStart = x;
      const len = x - curStart + 1;
      if (len > bestLen) {
        bestLen = len;
        bestStart = curStart;
      }
    } else {
      curStart = -1;
    }
  }
  return Math.round(bestStart + (bestLen - 1) * 0.5);
}

/**
 * Automatically inspects an image to determine if it is a multi-view composite sheet:
 * - 4x2 grid (4 columns: Front, Side L, Side R, Back; Row 2: corresponding layer maps)
 * - 4x1 grid (4 columns: Front, Side L, Side R, Back)
 * Uses connected-component figure isolation so wide side profiles (e.g. dragons with
 * long tails and wings) never get their tails/wings clipped or merged into adjacent views.
 */
export async function sliceCompositeSheet(
  sheetImg: HTMLImageElement,
  fileName: string = 'hoja_todo_en_uno.png'
): Promise<SlicedSheetResult> {
  const w = sheetImg.naturalWidth || sheetImg.width;
  const h = sheetImg.naturalHeight || sheetImg.height;
  const ratio = w / h;

  // If the image is roughly square or tall (single portrait / front-only photo)
  if (ratio < 1.15) {
    const images = emptySlots<HTMLImageElement>();
    const names = emptySlots<string>();
    images.front = sheetImg;
    names.front = fileName;
    return { images, names, isAllInOne: false, columns: 1 };
  }

  // Analysis resolution for connected-component figure isolation
  const scale = Math.min(1, 960 / Math.max(w, h));
  const sw = Math.max(64, Math.round(w * scale));
  const sh = Math.max(64, Math.round(h * scale));

  const probeCanvas = document.createElement('canvas');
  probeCanvas.width = sw;
  probeCanvas.height = sh;
  const pctx = probeCanvas.getContext('2d', { willReadFrequently: true });
  if (!pctx) {
    throw new Error('No se pudo inicializar el contexto 2D para recortar la hoja');
  }
  pctx.drawImage(sheetImg, 0, 0, sw, sh);
  const pData = pctx.getImageData(0, 0, sw, sh).data;

  // 1. Sample corners and top/bottom edges to detect background color
  let bgR = 0, bgG = 0, bgB = 0, bgA = 0, bgN = 0;
  const patch = Math.max(2, Math.min(8, Math.floor(Math.min(sw, sh) / 24)));
  const samplePoints = [
    [0, 0],
    [sw - patch, 0],
    [0, sh - patch],
    [sw - patch, sh - patch],
    [Math.floor(sw * 0.5), 0],
    [Math.floor(sw * 0.5), sh - patch],
  ];
  for (const [px, py] of samplePoints) {
    for (let dy = 0; dy < patch; dy++) {
      for (let dx = 0; dx < patch; dx++) {
        const idx = ((py + dy) * sw + (px + dx)) * 4;
        bgR += pData[idx];
        bgG += pData[idx + 1];
        bgB += pData[idx + 2];
        bgA += pData[idx + 3];
        bgN++;
      }
    }
  }
  bgR = Math.round(bgR / bgN);
  bgG = Math.round(bgG / bgN);
  bgB = Math.round(bgB / bgN);
  bgA = Math.round(bgA / bgN);
  const transparentBg = bgA < 32;
  const bgFillCss = transparentBg ? 'rgba(0,0,0,0)' : `rgb(${bgR},${bgG},${bgB})`;

  const isFgPixel = (x: number, y: number): boolean => {
    const idx = (y * sw + x) * 4;
    if (transparentBg) return pData[idx + 3] > 32;
    const dr = pData[idx] - bgR;
    const dg = pData[idx + 1] - bgG;
    const db = pData[idx + 2] - bgB;
    return dr * dr + dg * dg + db * db > 28 * 28;
  };

  // 2. ¿La hoja tiene 2 filas (fila de vistas + fila de mapas de capas)?
  //    No se decide por la proporción de la imagen -eso solo valía para hojas de 4 columnas-,
  //    sino buscando una franja horizontal realmente vacía a media altura. Así funciona igual
  //    con 2, 3, 4 o 5 columnas, cuyas proporciones no tienen nada que ver entre sí.
  const rowCounts = new Float32Array(sh);
  for (let y = 0; y < sh; y++) {
    let c = 0;
    for (let x = 0; x < sw; x++) {
      if (isFgPixel(x, y)) c++;
    }
    rowCounts[y] = c;
  }
  const smoothRow = new Float32Array(sh);
  for (let y = 0; y < sh; y++) {
    let acc = 0;
    let n = 0;
    for (let dy = -2; dy <= 2; dy++) {
      const yy = y + dy;
      if (yy >= 0 && yy < sh) {
        acc += rowCounts[yy];
        n++;
      }
    }
    smoothRow[y] = acc / n;
  }
  let rowMaxCount = 0;
  for (let y = 0; y < sh; y++) if (smoothRow[y] > rowMaxCount) rowMaxCount = smoothRow[y];

  // Se busca el hueco en la franja central y se mide la tinta A CADA LADO DE ESE HUECO, no de la
  // mitad de la imagen. Una sola fila de figuras centrada con mucho margen blanco arriba y abajo
  // (p. ej. un tiburón con patas en una hoja 2:1) tiene fondo vacío justo bajo los pies; antes eso
  // se tomaba por el hueco entre filas y los pies acababan como "mapas de capas" casi vacíos.
  const midY0 = Math.round(sh * 0.38);
  const midY1 = Math.round(sh * 0.62);
  const splitCandidate = findBestValley(smoothRow, midY0, midY1);
  let topInk = 0;
  let botInk = 0;
  for (let y = 0; y < sh; y++) {
    if (y < splitCandidate) topInk += rowCounts[y];
    else botInk += rowCounts[y];
  }
  // Ambas filas deben tener figuras de verdad, y el hueco estar prácticamente vacío.
  const hasTwoRows =
    ratio > 1.15 &&
    rowMaxCount > 0 &&
    smoothRow[splitCandidate] < rowMaxCount * 0.07 &&
    topInk > 0 &&
    botInk > 0 &&
    Math.min(topInk, botInk) / Math.max(topInk, botInk) > 0.25;

  const splitYSmall = hasTwoRows ? splitCandidate : sh;

  const rowSh = hasTwoRows ? splitYSmall : sh;

  // 3. Build a unified foreground mask for a single row (union of Row 0 and Row 1)
  const fgMask = new Uint8Array(sw * rowSh);
  const colCounts = new Float32Array(sw);
  for (let y = 0; y < rowSh; y++) {
    const y2 = hasTwoRows ? Math.min(sh - 1, y + splitYSmall) : y;
    for (let x = 0; x < sw; x++) {
      if (isFgPixel(x, y) || (hasTwoRows && isFgPixel(x, y2))) {
        fgMask[y * sw + x] = 1;
        colCounts[x]++;
      }
    }
  }

  // Perfiles de tinta por columna: el de la union de las dos filas y el de cada fila por separado.
  // Una fila puede tener un boceto suelto o una anotacion en el hueco entre dos vistas que las
  // funde en una sola banda; la otra fila suele estar limpia y da el reparto bueno.
  const colCountsRow0 = new Float32Array(sw);
  const colCountsRow1 = new Float32Array(sw);
  for (let y = 0; y < rowSh; y++) {
    const y2 = hasTwoRows ? Math.min(sh - 1, y + splitYSmall) : y;
    for (let x = 0; x < sw; x++) {
      if (isFgPixel(x, y)) colCountsRow0[x]++;
      if (hasTwoRows && isFgPixel(x, y2)) colCountsRow1[x]++;
    }
  }

  const smoothProfile = (src: Float32Array): Float32Array => {
    const out = new Float32Array(sw);
    for (let x = 0; x < sw; x++) {
      let acc = 0;
      let n = 0;
      for (let dx = -3; dx <= 3; dx++) {
        const xx = x + dx;
        if (xx >= 0 && xx < sw) {
          acc += src[xx];
          n++;
        }
      }
      out[x] = acc / n;
    }
    return out;
  };
  const smoothCol = smoothProfile(colCounts);

  // Cuántas columnas (vistas) hay: se cuentan las bandas verticales con tinta separadas por
  // huecos de fondo, en vez de dar por hecho que siempre son 4. Así una hoja de 5 columnas
  // (frente, perfil izq, perfil der, espalda y CENITAL) se reparte sola.
  const mergeGap = Math.max(2, Math.round(sw * 0.012));
  const minBandW = Math.max(4, Math.round(sw * 0.035));
  const detectBands = (profile: Float32Array): Array<[number, number]> => {
    let mx = 0;
    for (let x = 0; x < sw; x++) if (profile[x] > mx) mx = profile[x];
    const inkThreshold = Math.max(0.5, mx * 0.06);
    const raw: Array<[number, number]> = [];
    let runStart = -1;
    for (let x = 0; x < sw; x++) {
      const ink = profile[x] > inkThreshold;
      if (ink && runStart < 0) runStart = x;
      if ((!ink || x === sw - 1) && runStart >= 0) {
        raw.push([runStart, ink ? x : x - 1]);
        runStart = -1;
      }
    }
    // Unir bandas separadas por un hueco mínimo (antialias, una pata suelta) y tirar las motas.
    const merged: Array<[number, number]> = [];
    for (const band of raw) {
      const last = merged[merged.length - 1];
      if (last && band[0] - last[1] <= mergeGap) last[1] = band[1];
      else merged.push([band[0], band[1]]);
    }
    return merged.filter(([a, b]) => b - a + 1 >= minBandW);
  };

  // Se queda el reparto con MÁS vistas válidas: unión, fila de fotos o fila de mapas de capas.
  const candidates: Array<[number, number]>[] = [detectBands(smoothCol)];
  if (hasTwoRows) {
    candidates.push(detectBands(smoothProfile(colCountsRow0)));
    candidates.push(detectBands(smoothProfile(colCountsRow1)));
  }
  let figureBands = candidates[0];
  for (const cand of candidates) {
    if (COLUMN_LAYOUTS[cand.length] && cand.length > (COLUMN_LAYOUTS[figureBands.length] ? figureBands.length : 0)) {
      figureBands = cand;
    }
  }

  let nCols = figureBands.length;
  if (nCols <= 1 && !hasTwoRows) {
    const singleBandSpan =
      figureBands.length === 1 ? (figureBands[0][1] - figureBands[0][0] + 1) / sw : 0;
    // Si solo hay 1 figura detectada (no ocupa toda una tira de 4 personajes pegados), es una foto individual de frente
    if (singleBandSpan < 0.68 || ratio < 1.85) {
      const images = emptySlots<HTMLImageElement>();
      const names = emptySlots<string>();
      images.front = sheetImg;
      names.front = fileName;
      return { images, names, isAllInOne: false, columns: 1 };
    }
  }
  if (!COLUMN_LAYOUTS[nCols]) {
    // Sin bandas limpias: repartir en 4 columnas iguales (comportamiento histórico).
    nCols = 4;
    figureBands = [];
    for (let c = 0; c < 4; c++) {
      figureBands.push([Math.round((c * sw) / 4), Math.round(((c + 1) * sw) / 4) - 1]);
    }
  }

  // Cortes verticales: el punto medio del hueco entre dos bandas consecutivas.
  const splits: number[] = [0];
  for (let c = 0; c + 1 < nCols; c++) {
    const gapA = figureBands[c][1];
    const gapB = figureBands[c + 1][0];
    splits.push(
      gapB - gapA > 2
        ? findBestValley(smoothCol, gapA, gapB)
        : Math.round(0.5 * (gapA + gapB))
    );
  }
  splits.push(sw);

  const colOfX = (x: number): number => {
    for (let c = nCols - 1; c >= 1; c--) {
      if (x >= splits[c]) return c;
    }
    return 0;
  };

  // 4. Connected-Component Figure Isolation:
  // Keeps each figure's connected components intact (so a long dragon tail or wing tip
  // that crosses a vertical split line stays with its own body instead of being chopped off!)
  const compId = new Int32Array(sw * rowSh).fill(-1);
  const figOwner = new Int8Array(sw * rowSh).fill(-1);
  const queue = new Int32Array(sw * rowSh);
  const compArea: number[] = [];
  const compCol: number[] = [];
  const compMinDim: number[] = [];
  let nextComp = 0;

  for (let i0 = 0; i0 < sw * rowSh; i0++) {
    if (fgMask[i0] === 0 || compId[i0] >= 0) continue;
    const cid = nextComp++;
    let qh = 0;
    let qt = 0;
    queue[qt++] = i0;
    compId[i0] = cid;

    let minX = sw, maxX = 0;
    let minY = rowSh, maxY = 0;
    let sumX = 0;
    while (qh < qt) {
      const idx = queue[qh++];
      const cx = idx % sw;
      const cy = (idx / sw) | 0;
      if (cx < minX) minX = cx;
      if (cx > maxX) maxX = cx;
      if (cy < minY) minY = cy;
      if (cy > maxY) maxY = cy;
      sumX += cx;

      if (cx > 0 && fgMask[idx - 1] === 1 && compId[idx - 1] < 0) {
        compId[idx - 1] = cid;
        queue[qt++] = idx - 1;
      }
      if (cx < sw - 1 && fgMask[idx + 1] === 1 && compId[idx + 1] < 0) {
        compId[idx + 1] = cid;
        queue[qt++] = idx + 1;
      }
      if (cy > 0 && fgMask[idx - sw] === 1 && compId[idx - sw] < 0) {
        compId[idx - sw] = cid;
        queue[qt++] = idx - sw;
      }
      if (cy < rowSh - 1 && fgMask[idx + sw] === 1 && compId[idx + sw] < 0) {
        compId[idx + sw] = cid;
        queue[qt++] = idx + sw;
      }
    }

    const spanX = maxX - minX + 1;
    const spanY = maxY - minY + 1;
    compMinDim[cid] = Math.min(spanX, spanY);
    const meanX = sumX / qt;
    // If this component is a single figure (doesn't bridge two figures across ~1.8 column widths),
    // assign the entire connected component to the column of its center of mass!
    if (spanX < (sw * 1.76) / nCols) {
      const owner = colOfX(meanX);
      compArea[cid] = qt;
      compCol[cid] = owner;
      for (let k = 0; k < qt; k++) {
        figOwner[queue[k]] = owner;
      }
    } else {
      compArea[cid] = qt;
      compCol[cid] = -1;
      // Fallback if two figures touch: split at the vertical valley lines
      for (let k = 0; k < qt; k++) {
        const idx = queue[k];
        figOwner[idx] = colOfX(idx % sw);
      }
    }
  }

  // Dilate figOwner by 2 pixels into background so anti-aliased edges around tails/wings are preserved
  for (let pass = 0; pass < 2; pass++) {
    const prev = figOwner.slice();
    for (let y = 1; y < rowSh - 1; y++) {
      for (let x = 1; x < sw - 1; x++) {
        const i = y * sw + x;
        if (prev[i] >= 0) continue;
        const n =
          prev[i - 1] >= 0
            ? prev[i - 1]
            : prev[i + 1] >= 0
            ? prev[i + 1]
            : prev[i - sw] >= 0
            ? prev[i - sw]
            : prev[i + sw];
        if (n >= 0) figOwner[i] = n;
      }
    }
  }

  // Descartar los restos sueltos de cada columna: barras de escala, cotas, textos, firmas...
  // Son componentes aparte y diminutos comparados con la figura, pero si se cuelan en el recorte
  // acaban dentro de la silueta y el modelo sale con una repisa plana cruzándolo.
  const discarded = new Uint8Array(nextComp);
  {
    const maxAreaPerCol = new Float64Array(nCols);
    for (let cid = 0; cid < nextComp; cid++) {
      const col = compCol[cid];
      if (col >= 0 && compArea[cid] > maxAreaPerCol[col]) maxAreaPerCol[col] = compArea[cid];
    }
    // Una mota suelta se tira por tamaño; una regla de escala o una cota se tira además
    // por FORMA: son barras larguísimas y finas, y con el umbral de tamaño a secas se
    // colaban (la regla de "1.2 m" de una hoja real pesaba un 2,4% de la figura).
    const lineLike = Math.max(4, Math.round(sw * 0.025));
    for (let cid = 0; cid < nextComp; cid++) {
      const col = compCol[cid];
      if (col < 0) continue;
      const rel = compArea[cid] / Math.max(1, maxAreaPerCol[col]);
      if (rel < 0.02 || (rel < 0.12 && compMinDim[cid] <= lineLike)) discarded[cid] = 1;
    }
  }

  // Compute horizontal bounding box [colMinX, colMaxX] for each figure in full resolution
  const colBounds: Array<[number, number]> = [];
  for (let col = 0; col < nCols; col++) {
    let minX = splits[col];
    let maxX = splits[col + 1] - 1;
    let found = false;
    let fMin = sw - 1;
    let fMax = 0;
    for (let y = 0; y < rowSh; y++) {
      for (let x = 0; x < sw; x++) {
        const ci = compId[y * sw + x];
        if (figOwner[y * sw + x] === col && !(ci >= 0 && discarded[ci])) {
          if (x < fMin) fMin = x;
          if (x > fMax) fMax = x;
          found = true;
        }
      }
    }
    if (found && fMax > fMin) {
      const pad = Math.round(sw * 0.012);
      minX = Math.max(0, fMin - pad);
      maxX = Math.min(sw - 1, fMax + pad);
    }
    const fullX0 = Math.max(0, Math.round((minX / sw) * w));
    const fullX1 = Math.min(w, Math.round(((maxX + 1) / sw) * w));
    colBounds.push([fullX0, Math.max(fullX0 + 16, fullX1)]);
  }

  // Detect whether Row 0 or Row 1 contains the color-coded layer map:
  // In a layer map, pixels have pure high-saturation primary colors (bright blue, neon magenta, bright cyan, etc.).
  // In an original drawing, pixels have natural tones, shading, and gradients.
  let row0LayerScore = 0;
  let row1LayerScore = 0;
  if (hasTwoRows) {
    const isLayerPixel = (x: number, y: number): boolean => {
      const idx = (y * sw + x) * 4;
      const r = pData[idx];
      const g = pData[idx + 1];
      const b = pData[idx + 2];
      const mx = Math.max(r, g, b);
      const mn = Math.min(r, g, b);
      if (mx < 50 || (mx > 245 && mn > 240)) return false;
      const sat = mx > 0 ? (mx - mn) / mx : 0;
      if (sat > 0.55 && mx > 110) {
        if (
          (b > 140 && r < 110) ||
          (r > 140 && b > 130 && g < 90) ||
          (b > 140 && g > 140 && r < 90)
        ) {
          return true;
        }
      }
      return false;
    };
    for (let y = 0; y < rowSh; y++) {
      const y2 = Math.min(sh - 1, y + splitYSmall);
      for (let x = 0; x < sw; x++) {
        if (isLayerPixel(x, y)) row0LayerScore++;
        if (isLayerPixel(x, y2)) row1LayerScore++;
      }
    }
  }

  // Row index for original photos (0 by default) and for layer maps (1 by default)
  // If row 0 has significantly more layer-like colors, invert so the original photos always map to photo slots!
  const photoRow = hasTwoRows && row0LayerScore > row1LayerScore * 1.5 ? 1 : 0;
  const layerRow = hasTwoRows ? (photoRow === 0 ? 1 : 0) : -1;

  const rowH = hasTwoRows ? Math.round((splitYSmall / sh) * h) : h;

  const cropCell = async (col: number, row: number): Promise<HTMLImageElement> => {
    const [x0, x1] = colBounds[col];
    const cellW = x1 - x0;
    const y0 = row === 0 ? 0 : rowH;
    const cellH = row === 0 ? rowH : h - rowH;

    const cellCanvas = document.createElement('canvas');
    cellCanvas.width = cellW;
    cellCanvas.height = cellH;
    const cellCtx = cellCanvas.getContext('2d', { willReadFrequently: true });
    if (!cellCtx) {
      throw new Error('No se pudo inicializar el contexto 2D para recortar la hoja');
    }

    if (!transparentBg) {
      cellCtx.fillStyle = bgFillCss;
      cellCtx.fillRect(0, 0, cellW, cellH);
    }
    cellCtx.drawImage(sheetImg, x0, y0, cellW, cellH, 0, 0, cellW, cellH);

    // Mask out any pixels in this crop rectangle that belong to a neighboring figure (j !== col)
    const imgData = cellCtx.getImageData(0, 0, cellW, cellH);
    const d = imgData.data;
    for (let py = 0; py < cellH; py++) {
      const sy = Math.min(rowSh - 1, Math.floor((py / Math.max(1, cellH)) * rowSh));
      const syOff = sy * sw;
      for (let px = 0; px < cellW; px++) {
        const sx = Math.min(sw - 1, Math.floor(((x0 + px) / w) * sw));
        const owner = figOwner[syOff + sx];
        const ci = compId[syOff + sx];
        if ((owner >= 0 && owner !== col) || (ci >= 0 && discarded[ci])) {
          const o = (py * cellW + px) * 4;
          if (transparentBg) {
            d[o + 3] = 0;
          } else {
            d[o] = bgR;
            d[o + 1] = bgG;
            d[o + 2] = bgB;
            d[o + 3] = 255;
          }
        }
      }
    }
    cellCtx.putImageData(imgData, 0, 0);

    return imgFromDataUrl(cellCanvas.toDataURL('image/png'));
  };

  // Reparto de columnas segun COLUMN_LAYOUTS. Con 5 columnas la ultima es la VISTA SUPERIOR.
  // La fila de fotos (`photoRow`) llena los huecos de foto y la otra los de mapa de capas.
  const layout = COLUMN_LAYOUTS[nCols];
  const images = emptySlots<HTMLImageElement>();
  const names = emptySlots<string>();
  const basePrefix = fileName.replace(/\.[^/.]+$/, '');

  const photoCells = await Promise.all(layout.map((_, col) => cropCell(col, photoRow)));
  layout.forEach((slot, col) => {
    images[slot] = photoCells[col];
    names[slot] = `${basePrefix}_${SLOT_FILE_SUFFIX[slot] ?? slot}.png`;
  });

  if (hasTwoRows && layerRow >= 0) {
    const layerCells = await Promise.all(layout.map((_, col) => cropCell(col, layerRow)));
    layout.forEach((slot, col) => {
      const layerSlot = LAYER_OF[slot];
      if (!layerSlot) return;
      images[layerSlot] = layerCells[col];
      names[layerSlot] = `${basePrefix}_${SLOT_FILE_SUFFIX[layerSlot] ?? layerSlot}.png`;
    });
  }

  return { images, names, isAllInOne: true, columns: nCols };
}
