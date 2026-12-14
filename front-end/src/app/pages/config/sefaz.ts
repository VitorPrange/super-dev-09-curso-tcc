import { DatePipe } from '@angular/common';
import { Component, effect, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { formatarCnpj } from '../../core/financeiro';
import { ModoCiencia, SefazService, classeSelo } from '../../core/sefaz';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { ConfigNav } from './config-nav';

/** C5 — Conexão com a SEFAZ (homologação): certificado A1, busca por NSU, modo da ciência e lembrete. */
@Component({
  selector: 'app-cfg-sefaz',
  imports: [Icon, ConfigNav, DatePipe, RouterLink, CampoMascara],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Conexão com a SEFAZ</h1><p>Certificado digital e busca automática das notas no site do governo.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      @if (status.value(); as s) {
        <div class="card p24">
          <div class="row sb"><h2>Situação da conexão</h2><span class="badge {{ classe(s.selo) }}">{{ s.selo_texto }}</span></div>
          <div class="grid-3 small">
            <div class="col g4"><span class="mut">CNPJ consultado</span><span>{{ s.certificado_cnpj ? cnpj(s.certificado_cnpj) : s.cnpj_loja ? cnpj(s.cnpj_loja) : '—' }}</span></div>
            <div class="col g4"><span class="mut">Última busca</span><span>{{ s.ultima_consulta_em ? (s.ultima_consulta_em | date: "dd/MM 'às' HH:mm") + (s.ultimo_resultado ? ' · ' + s.ultimo_resultado : '') : 'Nenhuma ainda' }}</span></div>
            <div class="col g4"><span class="mut">Próxima busca</span><span>{{ !s.certificado ? '—' : s.proxima_consulta_em ? (s.proxima_consulta_em | date: "dd/MM 'às' HH:mm") : 'Liberada agora' }}</span></div>
          </div>
          @if (s.erro_conexao) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ s.erro_conexao }}</span></div> }
          <div class="row"><span class="small mut">Ambiente</span>
            <div class="chips"><span class="chip on">Homologação</span><span class="chip" title="Produção só depois de testar com o contador (D16)" aria-disabled="true">Produção</span></div></div>
          <div class="alert warn"><app-icon name="alert" /><span>Em homologação as notas são de teste, sem valor fiscal. Produção fica bloqueada até a validação com o contador.</span></div>
          <div class="setting"><div class="grow"><span class="strong">Frequência da busca</span><p>A SEFAZ limita a frequência das consultas: no mínimo 1 hora entre buscas, e 1 hora de espera quando não há nada novo. Documentos ficam disponíveis por até 90 dias.</p></div><span class="badge neu">De hora em hora</span></div>
          @if (s.eventos_pendentes_envio) {
            <div class="alert"><app-icon name="info" /><span class="grow">{{ s.eventos_pendentes_envio }} ciência(s) ou manifestação(ões) ainda não chegaram ao governo ({{ s.certificado ? 'sem conexão na hora; o Pet Agro tenta de novo a cada busca' : 'falta o certificado digital' }}).</span>
              @if (s.certificado) { <button type="button" class="btn sm" [disabled]="reenviando()" (click)="enviarPendentes()">{{ reenviando() ? 'Enviando…' : 'Enviar agora' }}</button> }</div>
          }
          <div class="row">
            <button type="button" class="btn" [disabled]="!s.pode_buscar || buscando()" [title]="s.motivo_espera ?? ''" (click)="buscar()"><app-icon name="refresh" [size]="16" />{{ buscando() ? 'Buscando…' : 'Buscar notas agora' }}</button>
            <a class="btn ghost" routerLink="/notas/importar">Importar XML manualmente</a>
          </div>
          @if (s.motivo_espera && s.certificado) { <p class="small mut">{{ s.motivo_espera }}.</p> }
        </div>

        <div class="card p24">
          <h2>Certificado digital</h2>
          @if (s.certificado) {
            <div class="inner row"><app-icon name="shield" class="acc" [size]="26" />
              <div class="grow col g4"><span class="strong">{{ s.certificado_titular ?? 'Certificado enviado' }}</span>
                <span class="small mut">{{ s.certificado_validade ? 'Válido até ' + (s.certificado_validade | date: 'dd/MM/yyyy') : '' }} · arquivo .pfx (A1)</span></div>
              <span class="badge" [class.red]="s.selo === 'CERTIFICADO_INVALIDO'">{{ s.selo === 'CERTIFICADO_INVALIDO' ? 'Vencido' : 'Válido' }}</span></div>
          } @else {
            <p class="small mut">Sem certificado, as notas entram só pelo "Importar XML".</p>
          }
          <form class="row" style="flex-wrap:wrap" (submit)="$event.preventDefault(); enviar(arq, senha)">
            <label class="btn"><app-icon name="upload" [size]="16" />{{ arquivo() ? arquivo()!.name : (s.certificado ? 'Trocar certificado' : 'Escolher certificado (.pfx)') }}
              <input #arq type="file" accept=".pfx,.p12" class="sr-only" (change)="arquivo.set($any($event.target).files?.[0] ?? null)" /></label>
            <label class="input" style="width:240px"><span class="sr-only">Senha do certificado</span><input #senha type="password" autocomplete="off" placeholder="Senha do certificado" /></label>
            <button type="submit" class="btn primary" [disabled]="!arquivo() || enviando()">{{ enviando() ? 'Enviando…' : 'Enviar certificado' }}</button>
          </form>
          <p class="small mut">O arquivo e a senha vão para o back-end e ficam na pasta secrets/ do servidor (fora do banco e do git). Nunca ficam salvos no navegador.</p>
        </div>

        <div class="card p24" role="radiogroup" aria-labelledby="titulo-ciencia">
          <h2 id="titulo-ciencia">Ciência da nota</h2>
          <button type="button" class="option" role="radio" [class.on]="modo() === 'MANUAL'" [attr.aria-checked]="modo() === 'MANUAL'" (click)="modo.set('MANUAL')">
            <span class="radio" [class.on]="modo() === 'MANUAL'"></span>
            <span class="col g4" style="text-align:left"><span class="strong">Manual <span class="badge sm">Recomendado</span></span><span class="small mut">Você vê o resumo (fornecedor e valor) e decide se dá a ciência. Você controla o que registra e evita registrar uma nota que não reconhece. Custo: um clique a mais e a espera até os itens chegarem.</span></span>
          </button>
          <button type="button" class="option" role="radio" [class.on]="modo() === 'AUTOMATICA'" [attr.aria-checked]="modo() === 'AUTOMATICA'" (click)="modo.set('AUTOMATICA')">
            <span class="radio" [class.on]="modo() === 'AUTOMATICA'"></span>
            <span class="col g4" style="text-align:left"><span class="strong">Automática</span><span class="small mut">O sistema registra a ciência assim que a nota chega e os itens chegam prontos. Implicações: (1) registra um evento que o fornecedor pode ver, inclusive em notas que você não reconhece; (2) a ciência não é manifestação final: toda nota com ciência exige a manifestação final no prazo; (3) o evento é assinado com o certificado da loja.</span></span>
          </button>
          <div class="alert warn"><app-icon name="alert" /><span>Converse com seu contador antes de usar o modo automático.</span></div>
          <div class="setting"><div class="grow"><label class="strong" for="dias-lembrete">Lembrar da manifestação final quando faltarem</label></div>
            <div class="input" style="width:110px"><input id="dias-lembrete" mascara="inteiro" inputmode="numeric" [numero]="dias()" (input)="dias.set(+$any($event.target).value || 0)" /><span class="suf">dias</span></div></div>
          <div class="row end"><button type="button" class="btn primary" [disabled]="!alterado() || salvando()" (click)="salvar()">Salvar</button></div>
        </div>
      } @else if (status.error()) {
        <div class="alert err" role="alert"><app-icon name="alert" /><span>Não foi possível ler a situação da conexão.</span></div>
      }
    </div>
  </div>
</div>`,
})
export class CfgSefaz {
  private readonly api = inject(SefazService);
  protected readonly classe = classeSelo;
  protected readonly cnpj = formatarCnpj;

  readonly status = rxResource({ stream: () => this.api.status() });
  readonly arquivo = signal<File | null>(null);
  readonly enviando = signal(false);
  readonly buscando = signal(false);
  readonly salvando = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);
  readonly modo = signal<ModoCiencia>('MANUAL');
  readonly dias = signal(30);

  constructor() {
    effect(() => {
      const s = this.status.value();
      if (s) {
        this.modo.set(s.modo_ciencia);
        this.dias.set(s.dias_lembrete_manifestacao);
      }
    });
  }

  alterado(): boolean {
    const s = this.status.value();
    return !!s && (s.modo_ciencia !== this.modo() || s.dias_lembrete_manifestacao !== this.dias());
  }

  enviar(campo: HTMLInputElement, senha: HTMLInputElement): void {
    const arquivo = this.arquivo();
    if (!arquivo) return;
    this.enviando.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    this.api.enviarCertificado(arquivo, senha.value).subscribe({
      next: (s) => {
        this.enviando.set(false);
        this.status.set(s);
        this.arquivo.set(null);
        campo.value = '';
        senha.value = '';
        this.mensagem.set('Certificado enviado e conferido.');
      },
      error: (e) => {
        this.enviando.set(false);
        senha.value = '';
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  readonly reenviando = signal(false);

  enviarPendentes(): void {
    this.reenviando.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    this.api.enviarPendentes().subscribe({
      next: (r) => {
        this.reenviando.set(false);
        this.mensagem.set(r.pendentes ? `${r.registrados} enviada(s). ${r.pendentes} ainda esperando (o Pet Agro tenta de novo sozinho).` : `${r.registrados} enviada(s) e aceita(s) pelo governo.`);
        this.status.reload();
      },
      error: (e) => { this.reenviando.set(false); this.erro.set(mensagemDeErro(e)); this.status.reload(); },
    });
  }

  buscar(): void {
    this.buscando.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    this.api.buscar().subscribe({
      next: (r) => {
        this.buscando.set(false);
        this.mensagem.set(r.mensagem);
        this.status.reload();
      },
      error: (e) => {
        this.buscando.set(false);
        this.erro.set(mensagemDeErro(e));
        this.status.reload();
      },
    });
  }

  salvar(): void {
    if (this.dias() < 1 || this.dias() > 180) {
      this.erro.set('O lembrete deve ser de 1 a 180 dias.');
      return;
    }
    this.salvando.set(true);
    this.erro.set(null);
    this.api.salvarConfig({ modo_ciencia: this.modo(), dias_lembrete_manifestacao: this.dias() }).subscribe({
      next: (s) => {
        this.salvando.set(false);
        this.status.set(s);
        this.mensagem.set('Configurações salvas.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
