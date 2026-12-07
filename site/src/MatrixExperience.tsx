import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import type { Language } from './content';
import './matrix.css';
import './matrix-scenes.css';

type Choice = 'red' | 'blue';
type Phase = 'calm' | 'glitch' | 'contact' | 'caught' | 'choice' | 'wake' | 'corridor' | 'crossing' | 'inside' | 'blue';

function MonitorRoom({ name, ru }: { name: string; ru: boolean }) {
  const [synced, setSynced] = useState(false);
  const [near, setNear] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSynced(true), 2800);
    return () => clearTimeout(timer);
  }, []);
  return <div className={`matrix-monitor-room${synced ? ' matrix-monitors-synced' : ''}${near ? ' matrix-monitor-close' : ''}`}>
    <div className="matrix-monitor-floor" aria-hidden="true" />
    <div className="matrix-monitor-wall">
      {Array.from({ length: 7 }, (_, column) => <div className="matrix-monitor-column" key={column} style={{ '--column': column - 3, '--depth': `${(column - 3) ** 2 * 9}px` } as CSSProperties}>
        {Array.from({ length: 5 }, (_, row) => {
          const center = column === 3 && row === 2;
          const variant = (column * 5 + row) % 3;
          const display = <><span className="matrix-bank-glass">
            <span className={`matrix-monitor-feed matrix-feed-${variant}`}>
              {variant === 0 ? <><small>narysh /</small><b>{ru ? 'Сергей' : 'Sergey'}<br />{ru ? 'Нарышев.' : 'Naryshev.'}</b><i /><i /><em>Weather App · Rust</em></>
                : variant === 1 ? <span className="matrix-mini-code">アイウエ 0101<br />101 カキ 001<br />スセソ 11010<br />0101 ナニヌ<br />タチツ 0101</span>
                : <><small>{ru ? 'ТЫ РЕШАЕШЬ' : 'YOUR CHOICE'}</small><span className="matrix-mini-pills"><i /><i /></span><em>{ru ? 'Остаться / проснуться' : 'Stay / wake up'}</em></>}
            </span>
            <span className="matrix-monitor-identity"><small>{center ? (ru ? 'Подключение установлено' : 'Connection established') : 'SIGNAL LOCKED'}</small><strong>{name}</strong><span>▍</span></span>
          </span><span className="matrix-bank-led" /></>;
          const style = { '--sync-delay': `${(Math.abs(column - 3) + Math.abs(row - 2)) * 150}ms` } as CSSProperties;
          return center
            ? <button className="matrix-bank-monitor matrix-main-monitor" key={row} style={style} type="button" disabled={near} onClick={() => { setSynced(true); setNear(true); }} aria-label={ru ? 'Подойти к центральному монитору' : 'Approach the central monitor'}>{display}</button>
            : <div className="matrix-bank-monitor" key={row} style={style} aria-hidden="true">{display}</div>;
        })}
      </div>)}
    </div>
    <div className="matrix-monitor-vignette" aria-hidden="true" />
    <div className="matrix-monitor-caption"><p aria-live="polite">{near ? (ru ? `Добро пожаловать, ${name.trim().split(/\s+/)[0]}.` : `Welcome, ${name.trim().split(/\s+/)[0]}.`) : (ru ? 'Нажми на центральный экран.' : 'Select the central screen.')}</p><a href={ru ? '/' : '/?lang=en'}>{ru ? 'Вернуться к визитке' : 'Back to the profile'}</a></div>
  </div>;
}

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
  children: (blueFlash: boolean) => ReactNode; language: Language; name: string; csrf: string;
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
  const [blueFlash, setBlueFlash] = useState(false);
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
    if (phase !== 'caught' && phase !== 'wake' && phase !== 'crossing') return;
    const timer = setTimeout(() => setPhase(phase === 'caught' ? 'choice' : phase === 'wake' ? 'corridor' : 'inside'), phase === 'caught' ? 1400 : phase === 'wake' ? 2400 : 1500);
    return () => clearTimeout(timer);
  }, [phase]);

  useEffect(() => {
    if (phase !== 'blue') return;
    const show = setTimeout(() => setBlueFlash(true), 550);
    const hide = setTimeout(() => setBlueFlash(false), 1950);
    return () => { clearTimeout(show); clearTimeout(hide); };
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
  function replay() { setDoorOpen(false); setBlueFlash(false); setPhase('calm'); setTyped(''); setArmed(false); setReplayKey(value => value + 1); window.scrollTo({ top: 0, behavior: 'instant' }); }
  const fullScreen = !['calm', 'glitch', 'blue'].includes(phase);
  const isRed = ['wake', 'corridor', 'crossing'].includes(phase);

  useEffect(() => {
    if (!fullScreen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = previousOverflow; };
  }, [fullScreen]);

  return <div className={`matrix-experience matrix-phase-${phase}`}>
    <div className={`matrix-original${phase === 'glitch' ? ' matrix-glitch' : ''}`} inert={fullScreen}>{children(blueFlash)}</div>
    {fullScreen && <section className="matrix-screen" ref={screen} tabIndex={-1} onPointerMove={event => {
      if (phase !== 'corridor' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      event.currentTarget.style.setProperty('--look-x', `${(event.clientX / innerWidth - .5) * 12}px`);
      event.currentTarget.style.setProperty('--look-y', `${(event.clientY / innerHeight - .5) * 8}px`);
    }} aria-label={ru ? 'Матрица' : 'The Matrix'}>
      {isRed && <>
        <div className="matrix-corridor">
          <div className="matrix-camera">
          <div className="matrix-floor" /><div className="matrix-ceiling" />
          <div className="matrix-wall matrix-wall-left" /><div className="matrix-wall matrix-wall-right" />
          <div className="matrix-overhead-light" /><div className="matrix-floor-beam" />
          <div className={`matrix-door-frame${doorOpen ? ' matrix-door-open' : ''}`} inert={phase === 'crossing'}>
            <div className="matrix-door-light" />
            <button type="button" className="matrix-door" onClick={() => setDoorOpen(true)} disabled={doorOpen || phase === 'wake'} aria-label={doorOpen ? (ru ? 'Дверь открыта' : 'Door is open') : (ru ? `Открыть дверь ${name}` : `Open ${name}'s door`)}><span className="matrix-door-label">{name}</span><span className="matrix-door-handle" /></button>
            {doorOpen && <button className="matrix-enter" type="button" onClick={() => setPhase('crossing')}>{ru ? 'Войти' : 'Enter'}</button>}
          </div>
          </div>
          <div className="matrix-fog" aria-hidden="true" />
        </div>
        <CodeRain opening={phase !== 'wake'} />
      </>}
      {phase === 'crossing' && <div className="matrix-white-flash" aria-hidden="true" />}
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
      {phase === 'inside' && <MonitorRoom name={name} ru={ru} />}
      {(phase === 'corridor' || phase === 'inside') && <footer className="matrix-bottom"><span>{ru ? 'Красная таблетка · выбор сохранён' : 'Red pill · choice saved'}</span><button type="button" onClick={replay}>{ru ? 'Изменить выбор' : 'Choose again'}</button><a href={ru ? '/' : '/?lang=en'}>{ru ? 'На главную' : 'Home'}</a></footer>}
    </section>}
    {phase === 'blue' && <div className="matrix-blue-note"><span>{ru ? 'Ты здесь не был.' : 'You were never here.'}</span><button type="button" onClick={replay}>{ru ? 'Зайти снова' : 'Go back in'}</button><button type="button" onClick={() => void onLogout()}>{ru ? 'Выйти' : 'Sign out'}</button></div>}
  </div>;
}
