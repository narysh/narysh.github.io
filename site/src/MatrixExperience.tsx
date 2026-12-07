import { useEffect, useRef, useState, type ReactNode } from 'react';
import type { Language } from './content';
import './matrix.css';

type Choice = 'red' | 'blue';
type Phase = 'calm' | 'glitch' | 'contact' | 'caught' | 'choice' | 'wake' | 'corridor' | 'inside' | 'blue';

function CodeRain({ opening }: { opening: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const context = element.getContext('2d');
    if (!context) return;
    let width = innerWidth, height = innerHeight;
    let drops: number[] = [], animation = 0, last = 0;
    const pointer = { x: width * .5, y: height * .48 };
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const resize = () => {
      width = innerWidth; height = innerHeight;
      const ratio = Math.min(devicePixelRatio, 1.25);
      element.width = width * ratio; element.height = height * ratio;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      drops = Array.from({ length: Math.ceil(width / 18) }, () => Math.random() * height / 20);
      context.fillStyle = '#010804'; context.fillRect(0, 0, width, height);
    };
    const move = (event: PointerEvent) => { pointer.x = event.clientX; pointer.y = event.clientY; };
    const glyphs = 'アイウエオカキクケコサシスセソタチツテトナニヌネノ012345789Z:=<>/';
    const draw = (now: number) => {
      animation = requestAnimationFrame(draw);
      if (document.hidden || now - last < (reduced ? 150 : 34)) return;
      last = now;
      context.globalCompositeOperation = 'source-over';
      context.fillStyle = opening ? 'rgba(0,8,3,.12)' : 'rgba(0,8,3,.18)';
      context.fillRect(0, 0, width, height);
      context.font = '15px monospace';
      drops.forEach((value, i) => {
        const x = i * 18, y = value * 20;
        context.fillStyle = i % 4 === 0 ? '#b7ffd1' : '#1f9f56';
        context.fillText(glyphs[Math.floor(Math.random() * glyphs.length)], x, y);
        if (y > height && Math.random() > .975) drops[i] = -Math.random() * 20;
        else drops[i] += reduced ? .2 : .55 + (i % 5) * .14;
      });
      if (opening) {
        const hole = context.createRadialGradient(pointer.x, pointer.y, 30, pointer.x, pointer.y, Math.min(290, width * .48));
        hole.addColorStop(0, 'rgba(0,0,0,1)'); hole.addColorStop(.55, 'rgba(0,0,0,.98)'); hole.addColorStop(1, 'rgba(0,0,0,0)');
        context.globalCompositeOperation = 'destination-out'; context.fillStyle = hole;
        context.fillRect(0, 0, width, height); context.globalCompositeOperation = 'source-over';
      }
    };
    resize(); animation = requestAnimationFrame(draw);
    window.addEventListener('resize', resize); window.addEventListener('pointermove', move, { passive: true });
    return () => { cancelAnimationFrame(animation); window.removeEventListener('resize', resize); window.removeEventListener('pointermove', move); };
  }, [opening]);
  return <canvas className="matrix-rain" ref={canvas} aria-hidden="true" />;
}

export default function MatrixExperience({ children, language, name, csrf, previousChoice, onLogout }: {
  children: ReactNode; language: Language; name: string; csrf: string;
  previousChoice: Choice | null; onLogout: () => Promise<void>;
}) {
  const ru = language === 'ru';
  const [phase, setPhase] = useState<Phase>('calm');
  const [previous, setPrevious] = useState(previousChoice);
  const [typed, setTyped] = useState('');
  const [armed, setArmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [replayKey, setReplayKey] = useState(0);
  const [doorOpen, setDoorOpen] = useState(false);
  const firstName = name.trim().split(/\s+/)[0] || name;
  const motionOrigin = useRef<{ x: number; y: number } | null>(null);
  const screen = useRef<HTMLElement>(null);
  const previousLine = previous
    ? (ru ? `С возвращением, ${firstName}.\nВ прошлый раз ты выбрал ${previous === 'red' ? 'красную' : 'синюю'}.` : `Welcome back, ${firstName}.\nLast time you chose ${previous}.`)
    : `${firstName}.\n${ru ? 'Ты уже вошёл.' : 'You are already in.'}`;
  const message = previousLine + '\n\n' + (ru ? 'Теперь не двигай мышь.' : 'Now, do not move your mouse.');

  useEffect(() => {
    const glitch = setTimeout(() => setPhase('glitch'), 1200);
    const contact = setTimeout(() => setPhase('contact'), 2300);
    return () => { clearTimeout(glitch); clearTimeout(contact); };
  }, [replayKey]);

  useEffect(() => {
    if (phase !== 'contact') return;
    setTyped(''); setArmed(false); motionOrigin.current = null;
    let count = 0;
    const timer = setInterval(() => {
      count++; setTyped(message.slice(0, count));
      if (count >= message.length) { clearInterval(timer); setArmed(true); }
    }, matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 38);
    return () => clearInterval(timer);
  }, [phase, message]);

  useEffect(() => {
    if (phase !== 'contact' || !armed) return;
    const move = (event: PointerEvent) => {
      const origin = motionOrigin.current;
      if (!origin) { motionOrigin.current = { x: event.clientX, y: event.clientY }; return; }
      if (Math.hypot(event.clientX - origin.x, event.clientY - origin.y) > 9) setPhase('caught');
    };
    const timer = setTimeout(() => setPhase('choice'), 5000);
    window.addEventListener('pointermove', move, { passive: true });
    return () => { clearTimeout(timer); window.removeEventListener('pointermove', move); };
  }, [phase, armed]);

  useEffect(() => {
    if (phase !== 'caught' && phase !== 'wake') return;
    const timer = setTimeout(() => setPhase(phase === 'caught' ? 'choice' : 'corridor'), phase === 'caught' ? 1400 : 1700);
    return () => clearTimeout(timer);
  }, [phase]);

  useEffect(() => {
    if (phase !== 'calm' && phase !== 'glitch' && phase !== 'blue') screen.current?.focus({ preventScroll: true });
  }, [phase]);

  async function choose(choice: Choice) {
    if (saving) return;
    setSaving(true); setError('');
    try {
      const response = await fetch('/api/magic/choice', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify({ choice }) });
      if (!response.ok) throw new Error('Choice not saved');
      setPrevious(choice); setDoorOpen(false); setPhase(choice === 'red' ? 'wake' : 'blue');
      window.scrollTo({ top: 0, behavior: 'instant' });
    } catch { setError(ru ? 'Не удалось сохранить выбор. Попробуй ещё раз.' : 'Could not save your choice. Please try again.'); }
    finally { setSaving(false); }
  }
  function replay() { setDoorOpen(false); setPhase('calm'); setTyped(''); setArmed(false); setReplayKey(value => value + 1); window.scrollTo({ top: 0, behavior: 'instant' }); }
  const fullScreen = !['calm', 'glitch', 'blue'].includes(phase);
  const isRed = ['wake', 'corridor', 'inside'].includes(phase);

  useEffect(() => {
    if (!fullScreen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = previousOverflow; };
  }, [fullScreen]);

  return <div className={`matrix-experience matrix-phase-${phase}`}>
    <div className={`matrix-original${phase === 'glitch' ? ' matrix-glitch' : ''}`} inert={fullScreen}>{children}</div>
    {fullScreen && <section className="matrix-screen" ref={screen} tabIndex={-1} aria-label={ru ? 'Матрица' : 'The Matrix'}>
      {isRed && <>
        <div className={`matrix-corridor${phase === 'inside' ? ' matrix-inside' : ''}`}>
          <div className="matrix-floor" /><div className="matrix-ceiling" />
          <div className="matrix-wall matrix-wall-left" /><div className="matrix-wall matrix-wall-right" />
          <div className={`matrix-door-frame${doorOpen ? ' matrix-door-open' : ''}`} inert={phase === 'inside'}>
            <div className="matrix-door-light" />
            <button type="button" className="matrix-door" onClick={() => setDoorOpen(true)} disabled={doorOpen || phase === 'wake'} aria-label={doorOpen ? (ru ? 'Дверь открыта' : 'Door is open') : (ru ? `Открыть дверь ${name}` : `Open ${name}'s door`)}><span className="matrix-door-label">{name}</span><span className="matrix-door-handle" /></button>
            {doorOpen && <button className="matrix-enter" type="button" onClick={() => setPhase('inside')}>{ru ? 'Войти' : 'Enter'}</button>}
          </div>
        </div>
        <CodeRain opening={phase !== 'wake'} />
      </>}
      <div className="matrix-scanlines" aria-hidden="true" />
      <header className="matrix-top"><span>narysh<span className="matrix-top-slash">/</span> <small>construct</small></span><button type="button" onClick={() => void onLogout()}>{ru ? 'Выйти' : 'Sign out'}</button></header>
      {(phase === 'contact' || phase === 'caught') && <div className="matrix-terminal" aria-live="polite"><pre>{phase === 'caught' ? (ru ? 'Я же просил.' : 'I asked you not to.') : typed}<span className="matrix-caret">▍</span></pre>{phase === 'contact' && armed && <button type="button" onClick={() => setPhase('choice')}>{ru ? 'Я не двигаюсь' : 'I am not moving'}</button>}</div>}
      {phase === 'choice' && <div className="matrix-choice">
        <p className="matrix-kicker">{ru ? 'Ты решаешь.' : 'Your choice.'}</p>
        <h1>{ru ? 'Остаться или проснуться?' : 'Stay or wake up?'}</h1>
        <div className="matrix-pills">
          <button type="button" className="matrix-pill-option matrix-red-option" onClick={() => void choose('red')} disabled={saving}><span className="matrix-pill matrix-red-pill" aria-hidden="true" /><strong>{ru ? 'Красная' : 'Red'}</strong><span>{ru ? 'Посмотреть, что за страницей' : 'See what is behind the page'}</span></button>
          <button type="button" className="matrix-pill-option matrix-blue-option" onClick={() => void choose('blue')} disabled={saving}><span className="matrix-pill matrix-blue-pill" aria-hidden="true" /><strong>{ru ? 'Синяя' : 'Blue'}</strong><span>{ru ? 'Вернуться к визитке' : 'Return to the profile'}</span></button>
        </div>
        <p className="matrix-save-status" role="status">{saving ? (ru ? 'Запоминаю твой выбор…' : 'Remembering your choice…') : error}</p>
      </div>}
      {phase === 'wake' && <p className="matrix-wake-message">{ru ? 'По ту сторону.' : 'The other side.'}</p>}
      {phase === 'corridor' && <div className="matrix-corridor-caption"><p>{doorOpen ? (ru ? 'Дверь открыта.' : 'The door is open.') : (ru ? 'Твоя дверь уже здесь.' : 'Your door is already here.')}</p><span>{doorOpen ? (ru ? 'Нажми «Войти», чтобы пройти дальше.' : 'Select Enter to continue.') : (ru ? 'Води курсором, чтобы раздвинуть код. Нажми на дверь.' : 'Move your cursor to part the code. Click the door.')}</span></div>}
      {phase === 'inside' && <div className="matrix-arrival"><p className="matrix-kicker">{ru ? 'Связь установлена' : 'Connection established'}</p><h1>{ru ? `Добро пожаловать, ${firstName}.` : `Welcome, ${firstName}.`}</h1><p>{ru ? 'Выбор сохранён. Когда вернёшься, я тебя вспомню.' : 'Your choice is saved. When you return, I will remember you.'}</p><a className="matrix-home" href={ru ? '/' : '/?lang=en'}>{ru ? 'Вернуться к визитке' : 'Back to the profile'}</a></div>}
      {(phase === 'corridor' || phase === 'inside') && <footer className="matrix-bottom"><span>{ru ? 'Красная таблетка · выбор сохранён' : 'Red pill · choice saved'}</span><button type="button" onClick={replay}>{ru ? 'Изменить выбор' : 'Choose again'}</button><a href={ru ? '/' : '/?lang=en'}>{ru ? 'На главную' : 'Home'}</a></footer>}
    </section>}
    {phase === 'blue' && <div className="matrix-blue-note"><span>{ru ? 'Ты здесь не был.' : 'You were never here.'}</span><button type="button" onClick={replay}>{ru ? 'Зайти снова' : 'Go back in'}</button><button type="button" onClick={() => void onLogout()}>{ru ? 'Выйти' : 'Sign out'}</button></div>}
  </div>;
}
