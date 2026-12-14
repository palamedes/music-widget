.pragma library

// The AudioAddict networks. Keep in step with helper/musicwidget/networks.py.
const all = [
    {key: "di", name: "DI.FM"},
    {key: "radiotunes", name: "RadioTunes"},
    {key: "rockradio", name: "RockRadio"},
    {key: "jazzradio", name: "JazzRadio"},
    {key: "classicalradio", name: "ClassicalRadio"},
    {key: "zenradio", name: "ZenRadio"},
]

const qualities = [
    {key: "premium_high", label: "320k MP3"},
    {key: "premium", label: "128k AAC"},
    {key: "premium_medium", label: "64k AAC-HE"},
]

function nameOf(key) {
    const n = all.find(n => n.key === key)
    return n ? n.name : key
}
