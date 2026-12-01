#let data = json("data.json")

#set page(paper: "a4", margin: 20mm)
#set text(size: 10pt)
#set par(justify: false)

#let money(minor) = str(calc.round(minor / 100, digits: 2))

#grid(
  columns: (1fr, 1fr),
  [*Invoice* #data.number],
  align(right)[Issued #data.issued_at],
)

#v(12pt)

#grid(
  columns: (1fr, 1fr),
  [
    *From*\
    #data.seller.name\
    #data.seller.address
  ],
  [
    *To*\
    #data.buyer.name\
    #data.buyer.address
  ],
)

#v(16pt)

#table(
  columns: (1fr, auto, auto),
  inset: 6pt,
  align: (left, right, right),
  [*Description*], [*Qty*], [*Amount*],
  ..data.lines
    .map(line => (
      line.description,
      str(line.quantity),
      money(line.unit_amount_minor),
    ))
    .flatten(),
)

#v(12pt)
#align(right)[
  *Total: #money(data.total.amount_minor) #data.currency*
]
