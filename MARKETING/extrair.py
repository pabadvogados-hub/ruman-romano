# -*- coding: utf-8 -*-
"""Extrai o texto de um video (link ou arquivo) para servir de fonte do conteúdo da semana.

  python MARKETING/extrair.py "https://youtube.com/watch?v=..." "pasta_de_saida"
  python MARKETING/extrair.py "C:\\caminho\\video.mp4" "pasta_de_saida"

Link: tenta a legenda (pt, depois en); se nao houver, baixa o audio e transcreve aqui.
Arquivo: transcreve aqui (faster-whisper, modelo small, CPU).
Grava fonte.txt na pasta de saida e imprime o caminho.

"""
import glob
import os
import re
import subprocess
import sys
import wave


def _vtt_para_texto(caminho):
    saida, ultima = [], ''
    for l in open(caminho, encoding='utf-8'):
        l = l.strip()
        if not l or '-->' in l or l.startswith(('WEBVTT', 'Kind:', 'Language:')):
            continue
        l = re.sub(r'<[^>]+>', '', l).strip()
        if l and l != ultima:
            saida.append(l)
            ultima = l
    return ' '.join(saida)


def _transcrever(midia, pasta):
    import numpy as np
    from faster_whisper import WhisperModel
    wav = os.path.join(pasta, '_audio.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', midia, '-ac', '1', '-ar', '16000', wav], check=True)
    w = wave.open(wav)
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    w.close()
    os.remove(wav)
    segs, info = WhisperModel('small', device='cpu', compute_type='int8').transcribe(a, vad_filter=True)
    return ' '.join(s.text.strip() for s in segs), info.language


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    fonte, pasta = sys.argv[1], sys.argv[2]
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, 'fonte.txt')
    if re.match(r'https?://', fonte):
        base = os.path.join(pasta, '_leg')
        subprocess.run(['yt-dlp', '--js-runtimes', 'node', '--skip-download', '--write-subs', '--write-auto-subs',
                        '--sub-langs', 'pt,pt-BR,pt-orig,en,en-orig', '--sub-format', 'vtt', '-o', base, fonte],
                       capture_output=True)
        vtts = sorted(glob.glob(base + '*.vtt'), key=lambda p: (0 if '.pt' in p else 1, p))
        if vtts:
            texto, origem = _vtt_para_texto(vtts[0]), 'legenda ' + vtts[0].split('.')[-2]
            for v in vtts:
                os.remove(v)
        else:
            audio = os.path.join(pasta, '_audio_fonte.m4a')
            r = subprocess.run(['yt-dlp', '--js-runtimes', 'node', '--no-progress', '-f',
                                'ba[language_preference>=10]/ba/b', '-o', audio, fonte], capture_output=True)
            if r.returncode != 0 or not os.path.exists(audio):
                raise SystemExit('Nao consegui baixar: ' + r.stderr.decode('utf-8', 'replace')[-400:])
            texto, idioma = _transcrever(audio, pasta)
            origem = 'transcricao local (%s)' % idioma
            os.remove(audio)
    else:
        if not os.path.exists(fonte):
            raise SystemExit('Arquivo nao encontrado: ' + fonte)
        texto, idioma = _transcrever(fonte, pasta)
        origem = 'transcricao local (%s)' % idioma
    open(destino, 'w', encoding='utf-8').write(texto)
    print('%s | %d palavras | %s' % (destino, len(texto.split()), origem))


if __name__ == '__main__':
    main()
