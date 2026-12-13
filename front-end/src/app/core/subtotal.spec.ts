import { subtotal } from './vendas';

describe('subtotal', () => {
  it('dá o mesmo centavo que o servidor', () => {
    expect(subtotal(0.488, 2055)).toBe(1003);
    expect(subtotal(1.04, 2055)).toBe(2137);
    expect(subtotal(3, 10400)).toBe(31200);
  });

  it('não perde o meio centavo na conta com decimais', () => {
    expect(subtotal(0.69, 1450)).toBe(1001); // 1000,5
    expect(subtotal(1.005, 100)).toBe(101); // 1.005 * 100 = 100,49999… em ponto flutuante
  });
});
