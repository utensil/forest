const systemTheme = matchMedia('(prefers-color-scheme: dark)')

function getThemePreference() {
    const theme = localStorage.getItem('theme')
    if (theme === 'light' || theme === 'dark' || theme === 'auto') {
        return theme
    }
    return 'auto'
}

function saveThemePreference(themePreference) {
    localStorage.setItem('theme', themePreference)
}

function getAppliedMode(themePreference) {
    if (themePreference === 'light') {
        return 'light'
    }
    if (themePreference === 'dark') {
        return 'dark'
    }
    if (systemTheme.matches) {
        return 'dark'
    }
    return 'light'
}

function setAppliedMode(mode) {
    document.documentElement.dataset.appliedMode = mode
}

function rotateThemePreference(themePreference) {
    if (themePreference === 'auto') {
        return 'light'
    }
    if (themePreference === 'light') {
        return 'dark'
    }
    return 'auto'
}

function updateThemeToggleLabel() {
    const themeToggle = document.getElementById('theme-toggle')
    if (!themeToggle) return
    const themePreference = getThemePreference()
    const appliedMode = getAppliedMode(themePreference)
    const nextThemePreference = rotateThemePreference(themePreference)
    const detail =
        themePreference === 'auto' ? `auto (${appliedMode})` : themePreference
    const label = `Theme: ${detail}; next: ${nextThemePreference}`
    themeToggle.title = label
    themeToggle.setAttribute('aria-label', label)
}

function applyThemePreference(themePreference) {
    document.documentElement.dataset.themePreference = themePreference
    setAppliedMode(getAppliedMode(themePreference))
    updateThemeToggleLabel()
}

function getLightPaperPreference() {
    const lightPaper = localStorage.getItem('light-paper')
    if (
        lightPaper === 'mix' ||
        lightPaper === 'near-white' ||
        lightPaper === 'sepia'
    ) {
        return lightPaper
    }
    return 'mix'
}

function saveLightPaperPreference(lightPaperPreference) {
    localStorage.setItem('light-paper', lightPaperPreference)
}

function rotateLightPaperPreference(lightPaperPreference) {
    if (lightPaperPreference === 'mix') {
        return 'near-white'
    }
    if (lightPaperPreference === 'near-white') {
        return 'sepia'
    }
    return 'mix'
}

function updateLightPaperToggleLabel() {
    const lightPaperToggle = document.getElementById('light-paper-toggle')
    if (!lightPaperToggle) return
    const lightPaperPreference = getLightPaperPreference()
    const nextLightPaperPreference =
        rotateLightPaperPreference(lightPaperPreference)
    const label = `Light paper: ${lightPaperPreference}; next: ${nextLightPaperPreference}`
    lightPaperToggle.title = label
    lightPaperToggle.setAttribute('aria-label', label)
}

function applyLightPaperPreference(lightPaperPreference) {
    document.documentElement.dataset.lightPaper = lightPaperPreference
    updateLightPaperToggleLabel()
}

function rotateFontPreferences(currentFont) {
    if (currentFont === 'serif') return 'mono'
    if (currentFont === 'mono') return 'sans'
    return 'serif'
}

function getFontPreference() {
    const font = localStorage.getItem('font')
    if (font === 'serif' || font === 'mono' || font === 'sans') {
        return font
    }
    return 'serif'
}

function saveFontPreference(font) {
    localStorage.setItem('font', font)
}

function setAppliedFont(font) {
    document.documentElement.dataset.appliedFont = font
}

function updateFontToggleLabel() {
    const fontToggle = document.getElementById('font-toggle')
    if (!fontToggle) return
    const fontPreference = getFontPreference()
    const nextFontPreference = rotateFontPreferences(fontPreference)
    const label = `Font: ${fontPreference}; next: ${nextFontPreference}`
    fontToggle.title = label
    fontToggle.setAttribute('aria-label', label)
}

function applyFontPreference(fontPreference) {
    setAppliedFont(fontPreference)
    updateFontToggleLabel()
}

function toggleFont() {
    const newFontPref = rotateFontPreferences(getFontPreference())
    saveFontPreference(newFontPref)
    applyFontPreference(newFontPref)
}

function toggleTheme() {
    const newThemePreference = rotateThemePreference(getThemePreference())
    saveThemePreference(newThemePreference)
    applyThemePreference(newThemePreference)
}

function toggleLightPaper() {
    const newLightPaperPreference = rotateLightPaperPreference(
        getLightPaperPreference(),
    )
    saveLightPaperPreference(newLightPaperPreference)
    applyLightPaperPreference(newLightPaperPreference)
}

function bindControl(controlId, action) {
    const control = document.getElementById(controlId)
    if (!control) return
    control.onclick = action
    if (control.getAttribute('role') !== 'button') return
    control.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault()
            action()
        }
    })
}

// AGENT-NOTE: Keep the persisted preference distinct from the applied mode so auto can follow device changes.
systemTheme.addEventListener('change', () => {
    if (getThemePreference() === 'auto') {
        applyThemePreference('auto')
    }
})

function search() {
    const ninja = document.querySelector('ninja-keys')
    const mode = document.documentElement.dataset.appliedMode
    ninja.setAttribute('class', mode)
    ninja.open()
}

function togglelang() {
    const article = document.querySelector('article')
    if (article) {
        article.classList.toggle('show-langblock')
    }
}

// on document ready
document.addEventListener('DOMContentLoaded', () => {
    bindControl('theme-toggle', toggleTheme)
    bindControl('light-paper-toggle', toggleLightPaper)
    bindControl('font-toggle', toggleFont)
    bindControl('search', search)
    applyThemePreference(getThemePreference())
    applyLightPaperPreference(getLightPaperPreference())
    applyFontPreference(getFontPreference())
    const langblock_toggle = document.getElementById('langblock-toggle')
    if (langblock_toggle) langblock_toggle.onclick = togglelang

    // Pre-index TOC entries once to avoid repeated querySelector scans during scroll.
    const tocEntriesById = new Map<string, HTMLElement>()
    const tocLeafById = new Map<string, boolean>()
    for (const el of document.querySelectorAll<HTMLElement>(
        'nav#toc [data-target^="#"]',
    )) {
        const target = el.getAttribute('data-target')
        if (!target) continue
        const id = target.slice(1)
        if (!tocEntriesById.has(id)) {
            tocEntriesById.set(id, el)
            tocLeafById.set(id, !el.parentElement?.querySelector('ul li'))
        }
    }

    // AGENT-NOTE: Keep collapsed <details> subtrees out of IntersectionObserver and sync data-expanded in O(1).
    const isHiddenInsideClosedDetails = (el: Element): boolean => {
        let cur = el.parentElement
        while (cur) {
            if (
                cur.tagName === 'DETAILS' &&
                !(cur as HTMLDetailsElement).open
            ) {
                return true
            }
            cur = cur.parentElement
        }
        return false
    }

    const openAllDetailsAbove = (el: Element | null): boolean => {
        let didOpen = false
        let cur = el
        while (cur) {
            if (cur.tagName === 'DETAILS') {
                const details = cur as HTMLDetailsElement
                if (!details.open) {
                    details.open = true
                    const section = details.parentElement
                    if (section && section.tagName === 'SECTION') {
                        section.dataset.expanded = 'true'
                    }
                    didOpen = true
                }
            }
            cur = cur.parentElement
        }
        return didOpen
    }

    const openTargetByHash = (hash: string, shouldScroll = false) => {
        if (!hash || hash.length < 2 || !hash.startsWith('#')) return
        let id: string
        try {
            id = decodeURIComponent(hash.slice(1))
        } catch {
            return
        }
        const target = document.getElementById(id)
        if (!target) return
        const didOpen = openAllDetailsAbove(target)
        if (shouldScroll && didOpen) {
            target.scrollIntoView()
        }
    }

    if (window.location.hash) {
        openTargetByHash(window.location.hash, true)
    }

    window.addEventListener('hashchange', () => {
        openTargetByHash(window.location.hash, true)
    })

    document.addEventListener('click', (event) => {
        const target = event.target
        if (!(target instanceof Element)) return
        const anchor = target.closest('a[href^="#"]')
        if (!(anchor instanceof HTMLAnchorElement)) return
        const href = anchor.getAttribute('href')
        if (href && href.length > 1) {
            openTargetByHash(href)
        }
    })

    let pendingTocScrollTarget: HTMLElement | null = null
    let tocScrollRaf = 0
    const scheduleTocScroll = (target: HTMLElement) => {
        pendingTocScrollTarget = target
        if (tocScrollRaf) return
        tocScrollRaf = requestAnimationFrame(() => {
            tocScrollRaf = 0
            if (pendingTocScrollTarget) {
                pendingTocScrollTarget.scrollIntoView({ block: 'center' })
                pendingTocScrollTarget = null
            }
        })
    }

    const observedLeaves = new Set<Element>()

    const content_out_of_sight_observer = new IntersectionObserver(
        (entries) => {
            for (const entry of entries) {
                const details = entry.target.querySelector(
                    'section > details[id]',
                )
                const id = details?.getAttribute('id')
                if (!id) continue

                const toc_entry = tocEntriesById.get(id)

                if (!entry.isIntersecting) {
                    if (toc_entry && tocLeafById.get(id)) {
                        const toc_container = toc_entry
                            .closest('li')
                            ?.parentElement?.closest('li')
                        if (toc_container)
                            toc_container.classList.remove('active')
                    }
                    content_out_of_sight_observer.unobserve(entry.target)
                }
            }
        },
    )

    const toc_out_of_sight_observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
            toc_out_of_sight_observer.unobserve(entry.target)
            if (!entry.isIntersecting && entry.target instanceof HTMLElement) {
                scheduleTocScroll(entry.target)
            }
        }
    })

    const observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
            const id = entry.target.getAttribute('id')
            if (!id) continue
            const toc_entry = tocEntriesById.get(id)
            if (!toc_entry || !tocLeafById.get(id)) continue

            if (entry.intersectionRatio > 0) {
                const toc_container = toc_entry
                    .closest('li')
                    ?.parentElement?.closest('li')
                if (toc_container) toc_container.classList.add('active')
                toc_out_of_sight_observer.observe(toc_entry)
            } else {
                const parentDetails = entry.target
                    .closest('details')
                    ?.parentElement?.closest('details')
                if (parentDetails) {
                    content_out_of_sight_observer.observe(parentDetails)
                }
            }
        }
    })

    const syncObservedLeavesIn = (root: ParentNode, open: boolean) => {
        for (const details of root.querySelectorAll('section > details[id]')) {
            const id = details.getAttribute('id')
            if (!id || !tocLeafById.get(id)) continue
            if (open && !isHiddenInsideClosedDetails(details)) {
                if (!observedLeaves.has(details)) {
                    observedLeaves.add(details)
                    observer.observe(details)
                }
            } else if (observedLeaves.delete(details)) {
                observer.unobserve(details)
            }
        }
    }

    // Track only visible leaf TOC sections (skipping anything inside collapsed <details>)
    const article = document.querySelector('article')
    if (article) {
        syncObservedLeavesIn(article, true)
    }

    document.addEventListener(
        'toggle',
        (event) => {
            const details = event.target
            if (!(details instanceof HTMLDetailsElement)) return
            const section = details.parentElement
            if (section && section.tagName === 'SECTION') {
                section.dataset.expanded = details.open ? 'true' : 'false'
            }
            if (details.closest('article')) {
                syncObservedLeavesIn(details, details.open)
            }
        },
        true,
    )
})

// Important to be first in the DOM, before the page body is parsed.
applyThemePreference(getThemePreference())
applyLightPaperPreference(getLightPaperPreference())
applyFontPreference(getFontPreference())
