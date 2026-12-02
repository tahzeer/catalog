#import "@preview/exp-resume:0.3.0": *

#let data = json("data.json")
#let person = data.person

#let pick(dict, keys) = {
  let out = (:)
  for key in keys {
    if key in dict {
      out.insert(key, dict.at(key))
    }
  }
  out
}

#let span(item) = {
  if "start" in item or "end" in item {
    dates-helper(
      start-date: if "start" in item { item.start } else { "" },
      end-date: if "end" in item { item.end } else { "" },
    )
  } else {
    ""
  }
}

#let bullets(item) = {
  if "bullets" in item {
    for bullet in item.bullets {
      [- #bullet]
    }
  }
}

#show: resume.with(
  person: pick(person, (
    "name",
    "location",
    "email",
    "email-text",
    "phone",
    "github",
    "github-text",
    "linkedin",
    "linkedin-text",
    "personal-site",
    "personal-site-text",
  )),
  placement: (name: center, contact: center),
  page: (
    accent-color: if "accent" in data { data.accent } else { "#26428b" },
    font: "New Computer Modern",
    paper: "a4",
  ),
)

#if "summary" in data [
  == Summary

  #data.summary
]

#if "education" in data [
  == Education

  #for item in data.education [
    #edu(..pick(item, ("institution", "degree", "location")), dates: span(item))
    #bullets(item)
  ]
]

#if "experience" in data [
  == Experience

  #for job in data.experience [
    #employer(..pick(job, ("company", "location")))[
      #for position in job.roles [
        #role(..pick(position, ("title",)), dates: span(position))
        #bullets(position)
      ]
    ]
  ]
]

#if "projects" in data [
  == Projects

  #for item in data.projects [
    #project(..pick(item, ("name", "technologies", "links")))
    #bullets(item)
  ]
]

#if "certificates" in data [
  == Certificates

  #for item in data.certificates [
    #certificates(..pick(item, ("name", "issuer", "url", "url-text", "date")))
  ]
]

#if "activities" in data [
  == Activities

  #for item in data.activities [
    #extracurriculars(..pick(item, ("activity",)), dates: span(item))
    #bullets(item)
  ]
]

#if "skills" in data [
  == Skills

  #for group in data.skills [
    #skills(..pick(group, ("category", "items")))
  ]
]
