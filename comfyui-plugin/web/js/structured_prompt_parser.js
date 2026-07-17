const SHOT_MARKER = /(?:镜头|分镜|shot|scene)\s*(?:第\s*)?(?:\d+|[一二三四五六七八九十百]+)/giu;
const DURATION = /(?:时长\s*[:：]?\s*)?(\d+(?:\.\d+)?)\s*(?:s(?:ec(?:ond)?s?)?|秒)/iu;
const GLOBAL_HEADING = /^\s{0,3}#{1,6}\s*(?:全局|固定|环境|人物|角色|道具|global|persistent|character|prop|environment).*$|^\s*(?:全局提示词|固定提示词|环境|人物|角色|固定道具|道具|global prompt)\s*[:：]\s*$/iu;
const SHOT_HEADING = /^\s{0,3}#{1,6}\s*(?:分镜|镜头|shots?|scenes?|timeline).*$|^\s*(?:分镜提示|镜头脚本|shots?|scenes?|timeline)\s*[:：]\s*$/iu;

function splitShots(text) {
  const matches = [...text.matchAll(SHOT_MARKER)];
  if (!matches.length) return [];
  return matches.map((match, index) => {
    const start = match.index;
    const end = index + 1 < matches.length ? matches[index + 1].index : text.length;
    return text.slice(start, end).trim();
  });
}

function firstShotIndex(text) {
  SHOT_MARKER.lastIndex = 0;
  const match = SHOT_MARKER.exec(text);
  SHOT_MARKER.lastIndex = 0;
  return match ? match.index : -1;
}

function stripMarkdownChrome(line) {
  return line
    .replace(/^\s{0,3}#{1,6}\s+/u, "")
    .replace(/^\s*[-*+]\s+/u, "")
    .replace(/^\s*\d+[.)]\s+/u, "")
    .trim();
}

function cleanGlobalPrompt(text) {
  return String(text ?? "")
    .split("\n")
    .filter(line => !GLOBAL_HEADING.test(line) && !SHOT_HEADING.test(line))
    .map(stripMarkdownChrome)
    .filter(Boolean)
    .join("\n")
    .trim();
}

function cleanPrompt(text) {
  return text
    .replace(/^\s*[|｜,，、;；:：.。\-—]+\s*/u, "")
    .replace(/^\s*(?:提示词|画面|内容|prompt)\s*(?:是|为)?\s*[:：]?\s*/iu, "")
    .replace(/^\s*[-*+]\s*/u, "")
    .replace(/\s+[|｜]\s*$/u, "")
    .trim();
}

export function parsePromptDocument(text, fps = 24) {
  const safeFps = Number.isFinite(Number(fps)) && Number(fps) > 0 ? Number(fps) : 24;
  const normalized = String(text ?? "").replace(/\r\n?/g, "\n");
  const shotStart = firstShotIndex(normalized);
  const globalPrompt = shotStart > 0 ? cleanGlobalPrompt(normalized.slice(0, shotStart)) : "";
  const chunks = splitShots(normalized);
  if (!chunks.length) {
    throw new Error("未识别到镜头标记。请使用类似格式：镜头1 1s，提示词是 xxx");
  }

  const shots = chunks.map((chunk, index) => {
    const duration = chunk.match(DURATION);
    if (!duration) throw new Error(`镜头 ${index + 1} 缺少时长，例如 1s 或 1秒。`);
    const seconds = Number(duration[1]);
    if (!Number.isFinite(seconds) || seconds <= 0) {
      throw new Error(`镜头 ${index + 1} 的时长无效。`);
    }

    const prompt = cleanPrompt(chunk.slice(duration.index + duration[0].length));
    if (!prompt) throw new Error(`镜头 ${index + 1} 缺少提示词。`);
    return {
      prompt,
      seconds,
      length: Math.max(1, Math.round(seconds * safeFps)),
    };
  });
  return { globalPrompt, shots };
}

export function parseStructuredPrompt(text, fps = 24) {
  return parsePromptDocument(text, fps).shots;
}

export function normalizeTimelineFrames(
  lengths,
  { previousMax, previousTotal, temporalStride = 8 } = {},
) {
  const safeStride = Math.max(1, Math.round(Number(temporalStride) || 8));
  const normalizedLengths = lengths.map(length => Math.max(1, Math.round(Number(length) || 1)));
  const total = normalizedLengths.reduce((sum, length) => sum + length, 0);
  const oldMax = Number(previousMax);
  const oldTotal = Number(previousTotal);
  const preservesInclusiveEndFrame =
    Number.isFinite(oldMax) && Number.isFinite(oldTotal) && oldMax === oldTotal + 1;
  const usesLtxFrameRule =
    preservesInclusiveEndFrame && (oldMax - 1) % safeStride === 0;

  let padding = 0;
  let maxFrames = total + (preservesInclusiveEndFrame ? 1 : 0);
  if (usesLtxFrameRule) {
    const targetContentFrames = Math.ceil(total / safeStride) * safeStride;
    padding = targetContentFrames - total;
    normalizedLengths[normalizedLengths.length - 1] += padding;
    maxFrames = targetContentFrames + 1;
  }

  return {
    lengths: normalizedLengths,
    maxFrames,
    padding,
    rule: usesLtxFrameRule ? "ltx-8n-plus-1" : (preservesInclusiveEndFrame ? "inclusive-plus-1" : "exact"),
  };
}
