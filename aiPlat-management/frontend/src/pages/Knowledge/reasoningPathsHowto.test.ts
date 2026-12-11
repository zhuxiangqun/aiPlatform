import { describe, expect, it } from 'vitest';
import { fdeGlossaryPromptText } from '../Diagnostics/fdeGlossary';
import { knowledgeBusinessGlossaryText } from '../../lib/consultantLayerA';
import {
  REASONING_PATHS_ADD_NODE_APPEND,
  REASONING_PATHS_ADD_NODE_APPEND_FROM_FDE,
  REASONING_PATHS_GLOSS_MEANING,
  REASONING_PATHS_HOWTO,
  REASONING_PATHS_REQUIRED_PHRASES,
} from './reasoningPathsHowto';

const OLD_UI_REGEX = /画面是表单不是图|每行英文关系名\+?目标类|每行写一句|匹配 TrainingProgram|禁止拖拽连线/;

function assertCanvasHowto(blob: string, label: string) {
  for (const need of REASONING_PATHS_REQUIRED_PHRASES) {
    expect(blob, `${label} missing «${need}»`).toContain(need);
  }
  expect(blob, `${label} teaches old form UI`).not.toMatch(OLD_UI_REGEX);
}

describe('reasoningPathsHowto SSOT sync', () => {
  it('howto anchors stay on canvas next-hop', () => {
    assertCanvasHowto(REASONING_PATHS_HOWTO, 'REASONING_PATHS_HOWTO');
    expect(REASONING_PATHS_ADD_NODE_APPEND).toContain('下一跳');
    expect(REASONING_PATHS_GLOSS_MEANING.length).toBeGreaterThan(10);
  });

  it('business glossary imports canvas howto anchors', () => {
    const gloss = knowledgeBusinessGlossaryText(5000);
    assertCanvasHowto(gloss, 'knowledgeBusinessGlossary');
  });

  it('FDE glossary keeps canvas terms without per-page guides', () => {
    const gloss = fdeGlossaryPromptText(6000);
    expect(gloss).toContain('下一跳');
    expect(gloss).toContain('需求缺口');
    expect(REASONING_PATHS_ADD_NODE_APPEND_FROM_FDE).toContain('下一跳');
  });
});
