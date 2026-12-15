import { describe, expect, it } from 'vitest';
import {
  formatOntologyLayersBrief,
  ontologyLayersClosed,
  probeOntologyLayers,
} from './fdeOntologyLayers';

describe('fdeOntologyLayers', () => {
  it('all missing', () => {
    const p = probeOntologyLayers({ hasDomain: false });
    expect(ontologyLayersClosed(p)).toBe(false);
    expect(formatOntologyLayersBrief(p)).toMatch(/均未见/);
  });

  it('closed when all evidence', () => {
    const p = probeOntologyLayers({
      hasDomain: true,
      domainId: 'lock-service',
      hasPassWhen: true,
      hasScenarioEval: true,
      actionCount: 2,
      canaryPassed: true,
    });
    expect(ontologyLayersClosed(p)).toBe(true);
    expect(formatOntologyLayersBrief(p)).toMatch(/均有证据/);
  });

  it('reports missing service', () => {
    const p = probeOntologyLayers({
      hasDomain: true,
      domainId: 'd',
      hasHonestyLocks: true,
      actionCount: 0,
    });
    expect(formatOntologyLayersBrief(p)).toMatch(/服务/);
  });
});
