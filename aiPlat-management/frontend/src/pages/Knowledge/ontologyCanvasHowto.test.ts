import { describe, expect, it } from 'vitest';
import { knowledgeBusinessGlossaryText } from '../../lib/consultantLayerA';
import {
  CANVAS_DRAG_GLOSS_MEANING,
  PLOT_CANVAS_HOWTO,
  PLOT_EDIT_APPEND,
  PLOT_REQUIRED_PHRASES,
  STRUCTURE_ADD_RELATION_APPEND,
  STRUCTURE_CANVAS_HOWTO,
  STRUCTURE_REQUIRED_PHRASES,
} from './ontologyCanvasHowto';

const OLD_POSITIVE =
  /问状态机拖拽：答高级编辑|问类关系结构拖拽：答手动画类|点「生成」保存拖拽|把「生成」当成保存拖拽/;

describe('ontologyCanvasHowto SSOT sync', () => {
  it('structure/plot howto have required anchors', () => {
    for (const need of STRUCTURE_REQUIRED_PHRASES) {
      expect(STRUCTURE_CANVAS_HOWTO).toContain(need);
    }
    for (const need of PLOT_REQUIRED_PHRASES) {
      expect(PLOT_CANVAS_HOWTO).toContain(need);
    }
    expect(STRUCTURE_CANVAS_HOWTO).not.toMatch(OLD_POSITIVE);
    expect(PLOT_CANVAS_HOWTO).not.toMatch(OLD_POSITIVE);
  });

  it('business glossary imports SSOT; append SSOT still exported for UI', () => {
    const gloss = knowledgeBusinessGlossaryText(5000);
    expect(gloss).toContain('保存情节');
    expect(gloss).toMatch(/把手/);
    expect(gloss).toContain(CANVAS_DRAG_GLOSS_MEANING.slice(0, 12));
    expect(gloss).not.toMatch(OLD_POSITIVE);
    expect(STRUCTURE_ADD_RELATION_APPEND.length).toBeGreaterThan(5);
    expect(PLOT_EDIT_APPEND.length).toBeGreaterThan(5);
  });
});
