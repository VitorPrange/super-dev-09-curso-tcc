import { HttpClient } from '@angular/common/http';
import { Component, ElementRef, effect, inject, signal, viewChild } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Subscription, forkJoin } from 'rxjs';
import { API_URL, mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { formatarCnpj } from '../../core/financeiro';
import { mascarar, soDigitos } from '../../core/mascaras';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';
import { ConfigNav } from './config-nav';

interface Loja {
  nome_loja: string;
  cnpj_loja: string | null;
  contato_loja: string | null;
  cep_loja: string | null;
  rua_loja: string | null;
  numero_loja: string | null;
  complemento_loja: string | null;
  bairro_loja: string | null;
  cidade_loja: string | null;
  uf_loja: string | null;
}

/** Resposta de /config/cep. Rua e bairro vêm vazios quando o CEP é da cidade inteira. */
interface EnderecoCep {
  rua: string;
  bairro: string;
  cidade: string;
  uf: string;
}

const DICA_CEP = 'Digite o CEP e o resto do endereço é preenchido.';

/** C1 — Loja e conta. */
@Component({
  selector: 'app-cfg-loja',
  imports: [Icon, ConfigNav, Escolha, Opcao, CampoMascara],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Loja e conta</h1><p>Dados da loja, que conferem as notas, e do seu usuário.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24">
        <h2>Dados da loja</h2>
        <p class="small mut">O CNPJ confere se as notas importadas são mesmo para esta loja.</p>
        <div class="field"><label for="l-nome">Nome da loja</label><div class="input"><input id="l-nome" maxlength="120" [value]="nomeLoja()" (input)="nomeLoja.set($any($event.target).value)" /></div></div>
        <div class="grid-2">
          <div class="field"><label for="l-cnpj">CNPJ</label><div class="input"><input id="l-cnpj" mascara="cnpj" inputmode="numeric" placeholder="00.000.000/0000-00" [value]="cnpj()" (input)="cnpj.set($any($event.target).value)" /></div>
            @if (sefazCnpj()) { <span class="hint">No certificado digital: {{ sefazCnpj() }}</span> }</div>
          <div class="field"><label for="l-contato">Telefone / WhatsApp</label><div class="input"><input id="l-contato" mascara="telefone" type="tel" autocomplete="tel" placeholder="(47) 99999-0000" [value]="contato()" (input)="contato.set($any($event.target).value)" /></div></div>
        </div>
        <fieldset class="endereco">
          <legend class="strong">Endereço</legend>
          <div class="grid-2">
            <div class="field"><label for="l-cep">CEP</label><div class="input"><input id="l-cep" mascara="cep" inputmode="numeric" autocomplete="postal-code" placeholder="00000-000" aria-describedby="l-cep-dica" [value]="cep()" (input)="digitarCep($any($event.target).value)" /></div>
              <span class="hint" id="l-cep-dica" role="status">{{ avisoCep() }}</span></div>
            <div class="field"><label for="l-bairro">Bairro</label><div class="input"><input id="l-bairro" maxlength="60" [value]="bairro()" (input)="bairro.set($any($event.target).value)" /></div></div>
          </div>
          <div class="field"><label for="l-rua">Rua</label><div class="input"><input id="l-rua" maxlength="255" autocomplete="address-line1" [value]="rua()" (input)="rua.set($any($event.target).value)" /></div></div>
          <div class="grid-2">
            <div class="field"><label for="l-numero">Número</label><div class="input"><input #campoNumero id="l-numero" maxlength="10" placeholder="Ex.: 120 ou S/N" [value]="numero()" (input)="numero.set($any($event.target).value)" /></div></div>
            <div class="field"><label for="l-complemento">Complemento (opcional)</label><div class="input"><input id="l-complemento" maxlength="60" placeholder="Ex.: sala 2, galpão" [value]="complemento()" (input)="complemento.set($any($event.target).value)" /></div></div>
          </div>
          <div class="grid-2">
            <div class="field"><label for="l-cidade">Cidade</label><div class="input"><input id="l-cidade" maxlength="60" autocomplete="address-level2" [value]="cidade()" (input)="cidade.set($any($event.target).value)" /></div></div>
            <div class="field"><label for="l-uf">Estado</label><app-escolha idCampo="l-uf" [valor]="uf()" (valorChange)="uf.set($any($event))">
              <app-opcao valor="" rotulo="Escolha…" />
              @for (u of ufs; track u) { <app-opcao [valor]="u" [rotulo]="u" /> }
            </app-escolha>
              <span class="small mut">Usado quando o sistema busca as notas no site do governo.</span></div>
          </div>
        </fieldset>
      </div>
      <div class="card p24">
        <h2>Sua conta</h2>
        <div class="grid-2">
          <div class="field"><label for="u-nome">Nome</label><div class="input"><input id="u-nome" maxlength="120" [value]="nome()" (input)="nome.set($any($event.target).value)" /></div></div>
          <div class="field"><label for="u-email">E-mail</label><div class="input"><input id="u-email" type="email" maxlength="120" [value]="email()" (input)="email.set($any($event.target).value)" /></div><span class="hint">Serve para entrar e para receber o link de "Esqueci minha senha".</span></div>
        </div>
        @if (!trocando()) {
          <div class="row sb inner"><div class="col g4"><span class="strong">Senha</span><span class="small mut">Usuário de entrada: {{ usuario.value()?.usuario }}</span></div>
            <button type="button" class="btn sm" (click)="trocando.set(true)">Trocar senha</button></div>
        } @else {
          <form class="inner col g8" (submit)="$event.preventDefault(); trocarSenha(atual, nova, repete)">
            <div class="grid-2">
              <div class="field"><label for="s-atual">Senha atual</label><div class="input"><input #atual id="s-atual" type="password" autocomplete="current-password" /></div></div>
              <div class="field"><label for="s-nova">Senha nova (mín. 8)</label><div class="input"><input #nova id="s-nova" type="password" autocomplete="new-password" minlength="8" /></div></div>
            </div>
            <div class="field"><label for="s-rep">Repita a senha nova</label><div class="input"><input #repete id="s-rep" type="password" autocomplete="new-password" /></div></div>
            <div class="row end"><button type="button" class="btn" (click)="trocando.set(false)">Cancelar</button><button type="submit" class="btn primary">Trocar senha</button></div>
          </form>
        }
      </div>
      <div class="save-bar"><button type="button" class="btn" (click)="descartar()">Descartar</button>
        <button type="button" class="btn primary" [disabled]="salvando()" (click)="salvar()">Salvar alterações</button></div>
    </div>
  </div>
</div>`,
  styles: `.endereco { border: 0; margin: 0; padding: 0; min-width: 0; display: flex; flex-direction: column; gap: 16px; } .endereco legend { padding: 0 0 12px; }`,
})
export class CfgLoja {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);

  readonly loja = rxResource({ stream: () => this.http.get<Loja>(`${API_URL}/config/loja`) });
  readonly usuario = rxResource({ stream: () => this.auth.eu() });
  readonly sefaz = rxResource({ stream: () => this.http.get<{ certificado_cnpj: string | null }>(`${API_URL}/sefaz/status`) });

  readonly nomeLoja = signal('');
  readonly cnpj = signal('');
  readonly contato = signal('');
  readonly cep = signal('');
  readonly rua = signal('');
  readonly numero = signal('');
  readonly complemento = signal('');
  readonly bairro = signal('');
  readonly cidade = signal('');
  readonly avisoCep = signal(DICA_CEP);
  private buscaCep?: Subscription;
  private readonly campoNumero = viewChild.required<ElementRef<HTMLInputElement>>('campoNumero');
  readonly uf = signal('');
  protected readonly ufs = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'];
  readonly nome = signal('');
  readonly email = signal('');
  readonly salvando = signal(false);
  readonly trocando = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);

  constructor() {
    effect(() => this.preencherLoja(this.loja.value()));
    effect(() => {
      const u = this.usuario.value();
      if (u) {
        this.nome.set(u.nome);
        this.email.set(u.email ?? '');
      }
    });
  }

  sefazCnpj(): string | null {
    const c = this.sefaz.value()?.certificado_cnpj;
    return c ? formatarCnpj(c) : null;
  }

  private preencherLoja(l: Loja | undefined): void {
    if (!l) return;
    this.nomeLoja.set(l.nome_loja);
    this.cnpj.set(l.cnpj_loja ? formatarCnpj(l.cnpj_loja) : '');
    // Contato antigo era texto livre: só formata o que é mesmo um telefone, para não cortar o resto.
    const contato = l.contato_loja ?? '';
    this.contato.set(/^\+?[\d\s()-]+$/.test(contato) ? mascarar('telefone', contato) : contato);
    this.buscaCep?.unsubscribe();
    this.avisoCep.set(DICA_CEP);
    this.cep.set(mascarar('cep', l.cep_loja ?? ''));
    this.rua.set(l.rua_loja ?? '');
    this.numero.set(l.numero_loja ?? '');
    this.complemento.set(l.complemento_loja ?? '');
    this.bairro.set(l.bairro_loja ?? '');
    this.cidade.set(l.cidade_loja ?? '');
    this.uf.set(l.uf_loja ?? '');
  }

  /** Com os 8 números, busca o endereço. Digitar de novo cancela a busca anterior. */
  digitarCep(texto: string): void {
    if (texto === this.cep()) return;
    this.cep.set(texto);
    this.buscaCep?.unsubscribe();
    const cep = soDigitos(texto);
    if (cep.length !== 8) return this.avisoCep.set(DICA_CEP);
    this.avisoCep.set('Buscando o endereço…');
    this.buscaCep = this.http.get<EnderecoCep>(`${API_URL}/config/cep/${cep}`).subscribe({
      next: (e) => {
        // Outro CEP, outro endereço: o que ele não traz fica vazio, em vez de sobrar da rua antiga.
        this.rua.set(e.rua);
        this.bairro.set(e.bairro);
        this.cidade.set(e.cidade);
        this.uf.set(e.uf);
        this.avisoCep.set(e.rua ? 'Endereço preenchido. Falta o número.' : 'CEP da cidade inteira: preencha a rua, o bairro e o número.');
        if (e.rua && document.activeElement?.id === 'l-cep') this.campoNumero().nativeElement.focus();
      },
      error: (e) => this.avisoCep.set(mensagemDeErro(e, 'Não consegui buscar o CEP. Preencha o endereço à mão.')),
    });
  }

  descartar(): void {
    this.preencherLoja(this.loja.value());
    const u = this.usuario.value();
    this.nome.set(u?.nome ?? '');
    this.email.set(u?.email ?? '');
    this.erro.set(null);
  }

  salvar(): void {
    const cnpj = soDigitos(this.cnpj());
    if (cnpj && cnpj.length !== 14) return this.erro.set('O CNPJ tem 14 dígitos.');
    const contato = soDigitos(this.contato());
    if (this.contato().trim() && contato.length !== 10 && contato.length !== 11) return this.erro.set('O telefone precisa de DDD e número, como (47) 99999-0000.');
    const cep = soDigitos(this.cep());
    if (cep && cep.length !== 8) return this.erro.set('O CEP tem 8 dígitos.');
    if (!this.nome().trim()) return this.erro.set('Informe o seu nome.');
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(this.email().trim())) return this.erro.set('Informe um e-mail válido: é ele que recebe o link de senha.');
    this.salvando.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    forkJoin([
      this.http.put<Loja>(`${API_URL}/config/loja`, {
        nome_loja: this.nomeLoja().trim(), cnpj_loja: cnpj || null, contato_loja: contato || null, cep_loja: cep || null,
        rua_loja: this.rua().trim() || null, numero_loja: this.numero().trim() || null, complemento_loja: this.complemento().trim() || null,
        bairro_loja: this.bairro().trim() || null, cidade_loja: this.cidade().trim() || null, uf_loja: this.uf() || null,
      }),
      this.auth.alterarPerfil(this.nome().trim(), this.email().trim()),
    ]).subscribe({
      next: ([l, u]) => {
        this.salvando.set(false);
        this.loja.set(l);
        this.usuario.set(u);
        this.mensagem.set('Alterações salvas.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  trocarSenha(atual: HTMLInputElement, nova: HTMLInputElement, repete: HTMLInputElement): void {
    if (nova.value.length < 8) return this.erro.set('A senha nova precisa de pelo menos 8 caracteres.');
    if (nova.value !== repete.value) return this.erro.set('As duas senhas novas não conferem.');
    this.erro.set(null);
    this.auth.trocarSenha(atual.value, nova.value).subscribe({
      next: () => {
        atual.value = nova.value = repete.value = '';
        this.trocando.set(false);
        this.mensagem.set('Senha trocada.');
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
