import { describe, expect, it } from 'vitest';
import { FDE_CONSULTANT_GUIDES } from '../Diagnostics/fdeConsultantGuides';
import { fdeGlossaryPromptText } from '../Diagnostics/fdeGlossary';
import {
  KNOWLEDGE_BUSINESS_CONSULTANT_GUIDES,
  knowledgeBusinessGlossaryText,
} from '../../lib/consultantLayerA';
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
  it('howto itself has required anchors', () => {
    assertCanvasHowto(REASONING_PATHS_HOWTO, 'REASONING_PATHS_HOWTO');
    assertCanvasHowto(REASONING_PATHS_GLOSS_MEANING, 'GLOSS');
  });

  it('business glossary + guides import SSOT (no parallel copy drift)', () => {
    // 只核 SSOT 正文 + guide.append；pack 截断不挡锚点自检
    assertCanvasHowto(REASONING_PATHS_GLOSS_MEANING, 'GLOSS_MEANING');
    const gloss = knowledgeBusinessGlossaryText(6000);
    expect(gloss, 'pack must keep 下一跳').toContain('下一跳');
    expect(gloss, 'pack must keep 添加一条诊断路径').toContain('添加一条诊断路径');

    const add = KNOWLEDGE_BUSINESS_CONSULTANT_GUIDES.find((g) => g.id === 'paths_add_node');
    expect(add?.append).toBe(REASONING_PATHS_ADD_NODE_APPEND);
    expect(String(add?.append || '')).toContain('下一跳');
  });

  it('FDE glossary + guides stay on canvas howto', () => {
    const gloss = fdeGlossaryPromptText(6000);
    expect(gloss).toContain('下一跳');
    expect(gloss).toContain('需求缺口');

    const add = (FDE_CONSULTANT_GUIDES as readonly { id: string; append: string }[]).find(
      (g) => g.id === 'paths_add_node',
    );
    expect(add?.append).toBe(REASONING_PATHS_ADD_NODE_APPEND_FROM_FDE);
  });
});
