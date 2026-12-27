const status = document.querySelector('[role=status]')

for (const button of document.querySelectorAll('[data-copy]')) {
  const source = document.getElementById(button.dataset.copy)
  const label = button.textContent
  let timer
  const say = (text) => {
    button.textContent = status.textContent = text
    clearTimeout(timer)
    timer = setTimeout(() => { button.textContent = label; status.textContent = '' }, 2000)
  }
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(source.textContent)
      say(button.dataset.done)
    } catch {
      getSelection().selectAllChildren(source)
      say('Ctrl+C')
    }
  })
}

// The drop looks at the pointer: 11 yaws by 5 pitches in one sheet.
const drop = document.querySelector('.regard')
const still = matchMedia('(prefers-reduced-motion: reduce)')
let at = { x: 7, y: 2 }, goal = { x: 7, y: 2 }, frame = 0, last = 0

function step(now) {
  if (now - last > 32) {
    last = now
    at.x += Math.sign(goal.x - at.x)
    at.y += Math.sign(goal.y - at.y)
    drop.style.setProperty('--x', at.x)
    drop.style.setProperty('--y', at.y)
  }
  frame = at.x === goal.x && at.y === goal.y ? 0 : requestAnimationFrame(step)
}

addEventListener('pointermove', (event) => {
  if (still.matches) return
  const box = drop.getBoundingClientRect()
  if (box.bottom < 0) return
  const reach = (delta, half, distance) => Math.round(half + half * Math.max(-1, Math.min(1, delta / distance)))
  goal = {
    x: reach(event.clientX - (box.left + box.width / 2), 5, Math.max(420, innerWidth * 0.5)),
    y: reach(event.clientY - (box.top + box.height * 0.6), 2, 420),
  }
  frame ||= requestAnimationFrame(step)
}, { passive: true })
