import { Component, effect, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { mensagemDeErro } from '../../core/api';
import { CobrancaPix, ConfigPix, PixService, TipoChavePix, mascaraChavePix } from '../../core/vendas';
import { Escolha, Opcao } from '../../shared/escolha';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';

const TIPOS: { valor: TipoChavePix; nome: string; exemplo: string }[] = [
  { valor: 'CNPJ', nome: 'CNPJ', exemplo: '00.000.000/0000-00' },
  { valor: 'CPF', nome: 'CPF', exemplo: '000.000.000-00' },
  { valor: 'TELEFONE', nome: 'Celular', exemplo: '(47) 99999-0000' },
  { valor: 'EMAIL', nome: 'E-mail', exemplo: 'loja@exemplo.com' },
  { valor: 'ALEATORIA', nome: 'Chave aleatória', exemplo: '123e4567-e89b-12d3-a456-426614174000' },
];

const VAZIO: ConfigPix = { pix_tipo_chave: null, pix_chave: null, pix_nome: null, pix_cidade: null };

/** C9 — Pix: dados do QR code que aparece na venda rápida ao escolher Pix. */
@Component({
  selector: 'app-cfg-pix',
  imports: [ConfigNav, Icon, Escolha, Opcao],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Pix</h1><p>Com a chave preenchida, a venda rápida mostra um QR code com o valor da compra quando você escolhe Pix.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    @if (form(); as f) {
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24">
        <h2>Chave e recebedor</h2>
        <p class="small mut">Use a mesma chave cadastrada no banco da loja. O dinheiro cai direto na conta dessa chave.</p>
        <div class="grid-2">
          <div class="field"><label for="pix-tipo">Tipo da chave</label>
            <app-escolha idCampo="pix-tipo" [valor]="f.pix_tipo_chave ?? ''" (valorChange)="mudarTipo($any($event) || null)">
              <app-opcao valor="" rotulo="Escolha…" />
              @for (t of tipos; track t.valor) { <app-opcao [valor]="t.valor" [rotulo]="t.nome" /> }
            </app-escolha></div>
          <div class="field"><label for="pix-chave">Chave Pix</label><div class="input"><input id="pix-chave" maxlength="77" [attr.inputmode]="numerica() ? 'numeric' : null" [type]="f.pix_tipo_chave === 'EMAIL' ? 'email' : 'text'" autocomplete="off" spellcheck="false" [disabled]="!f.pix_tipo_chave" [placeholder]="exemplo()" [value]="f.pix_chave ?? ''" (input)="digitarChave($any($event.target))" /></div></div>
        </div>
        <div class="grid-2">
          <div class="field"><label for="pix-nome">Nome do recebedor</label><div class="input"><input id="pix-nome" maxlength="25" placeholder="Ex.: AGROPECUARIA PAM" [value]="f.pix_nome ?? ''" (input)="mudar({ pix_nome: $any($event.target).value })" /></div>
            <span class="hint">Até 25 letras, sem acento. Aparece no app do banco do cliente.</span></div>
          <div class="field"><label for="pix-cidade">Cidade</label><div class="input"><input id="pix-cidade" maxlength="15" placeholder="Ex.: GASPAR" [value]="f.pix_cidade ?? ''" (input)="mudar({ pix_cidade: $any($event.target).value })" /></div>
            <span class="hint">Até 15 letras, sem acento.</span></div>
        </div>
        <p class="small mut">Para desligar o QR code na venda, apague a chave e salve.</p>
      </div>
      @if (teste(); as t) {
        <div class="card p24 row g24 teste">
          <img [src]="t.imagem" width="180" height="180" alt="QR code de teste de R$ 1,00" />
          <div class="col g8 grow">
            <h2>Confira no celular</h2>
            <p class="small mut">QR code de teste de R$ 1,00. Leia com o app do banco e confira o nome, a cidade e o valor. Não precisa pagar.</p>
            <span class="small"><span class="strong">Recebedor:</span> {{ t.nome }} · {{ t.cidade }}</span>
            <span class="small"><span class="strong">Chave:</span> {{ t.chave }}</span>
          </div>
        </div>
      }
      <div class="save-bar"><button type="button" class="btn" [disabled]="!alterado()" (click)="descartar()">Descartar</button>
        <button type="button" class="btn primary" [disabled]="!alterado() || salvando()" (click)="salvar()">Salvar alterações</button></div>
    </div>
    }
  </div>
</div>`,
  styles: `.teste img { border: 1px solid var(--line); border-radius: var(--r); flex: none; }`,
})
export class CfgPix {
  private readonly api = inject(PixService);
  protected readonly tipos = TIPOS;
  readonly atual = rxResource({ stream: () => this.api.config() });
  readonly form = signal<ConfigPix | null>(null);
  readonly alterado = signal(false);
  readonly salvando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly mensagem = signal<string | null>(null);
  readonly teste = signal<CobrancaPix | null>(null);

  constructor() {
    effect(() => {
      const c = this.atual.value();
      if (c) {
        this.form.set(this.formatado(c));
        this.carregarTeste(c);
      }
    });
  }

  exemplo(): string {
    return TIPOS.find((t) => t.valor === this.form()?.pix_tipo_chave)?.exemplo ?? 'Escolha o tipo primeiro';
  }

  numerica(): boolean {
    const t = this.form()?.pix_tipo_chave;
    return t === 'CPF' || t === 'CNPJ' || t === 'TELEFONE';
  }

  /** Aplica a máscara do tipo e devolve ao campo (o cursor fica no fim). */
  digitarChave(campo: HTMLInputElement): void {
    const valor = mascaraChavePix(this.form()?.pix_tipo_chave ?? null, campo.value);
    campo.value = valor;
    this.mudar({ pix_chave: valor });
  }

  /** Trocar o tipo refaz a máscara do que já foi digitado. */
  mudarTipo(tipo: TipoChavePix | null): void {
    const chave = this.form()?.pix_chave ?? '';
    this.mudar({ pix_tipo_chave: tipo, pix_chave: chave ? mascaraChavePix(tipo, chave) : chave });
  }

  private formatado(c: ConfigPix): ConfigPix {
    return { ...c, pix_chave: c.pix_chave ? mascaraChavePix(c.pix_tipo_chave, c.pix_chave) : c.pix_chave };
  }

  mudar(parcial: Partial<ConfigPix>): void {
    this.form.update((f) => (f ? { ...f, ...parcial } : f));
    this.alterado.set(true);
    this.mensagem.set(null);
  }

  descartar(): void {
    this.form.set(this.formatado(this.atual.value() ?? VAZIO));
    this.alterado.set(false);
    this.erro.set(null);
  }

  salvar(): void {
    const f = this.form();
    if (!f) return;
    this.salvando.set(true);
    this.erro.set(null);
    const limpo = (v: string | null) => v?.trim() || null;
    this.api.salvar({ ...f, pix_chave: limpo(f.pix_chave), pix_nome: limpo(f.pix_nome), pix_cidade: limpo(f.pix_cidade) }).subscribe({
      next: (c) => {
        this.salvando.set(false);
        this.alterado.set(false);
        this.atual.set(c);
        this.mensagem.set(c.pix_chave ? 'Pix salvo. A venda rápida já mostra o QR code.' : 'Pix desligado na venda rápida.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  private carregarTeste(c: ConfigPix): void {
    if (!c.pix_chave) {
      this.teste.set(null);
      return;
    }
    this.api.cobranca(100).subscribe({ next: (t) => this.teste.set(t), error: () => this.teste.set(null) });
  }
}
