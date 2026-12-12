import { Service, signal } from '@angular/core';

const CHAVE = 'pam-agro-versao-inicio';

export type VersaoInicio = 'lista' | 'numeros' | 'assuntos' | 'cupom';

export const VERSOES_INICIO: { valor: VersaoInicio; nome: string; texto: string; bomPara: string }[] = [
  { valor: 'lista', nome: '1. Lista do dia', texto: 'Uma coluna só: cada pendência é uma linha com o botão que resolve. O que está atrasado vem primeiro.',
    bomPara: 'saber o que fazer, uma coisa de cada vez.' },
  { valor: 'numeros', nome: '2. Números', texto: 'Quatro números grandes em cima, clicáveis. Embaixo, a nota mais recente e os produtos com estoque baixo.',
    bomPara: 'bater o olho e ver a situação da loja.' },
  { valor: 'assuntos', nome: '3. Por assunto', texto: 'Três colunas: notas, contas e estoque. Cada uma com a sua situação e o seu botão.',
    bomPara: 'quem cuida de um assunto por vez.' },
  { valor: 'cupom', nome: '4. Atalhos e pendências', texto: 'Tela dividida ao meio, como a Venda rápida: à esquerda, o que você mais usa; à direita, as pendências num cupom.',
    bomPara: 'quem passa o dia vendendo e só confere o resto.' },
];

/** Opções em teste (Configurações > Testes). Ficam só neste navegador; não vão para o banco. */
@Service()
export class TestesService {
  private readonly _versaoInicio = signal<VersaoInicio>(
    VERSOES_INICIO.find((v) => v.valor === localStorage.getItem(CHAVE))?.valor ?? 'lista',
  );
  readonly versaoInicio = this._versaoInicio.asReadonly();

  usarVersaoInicio(v: VersaoInicio): void {
    localStorage.setItem(CHAVE, v);
    this._versaoInicio.set(v);
  }
}
