---
layout: default
permalink: /
redirect_from:
  - /about/
  - /about.html
---

<section class="profile" aria-labelledby="profile-name">
  <img class="portrait" src="{{ site.author.avatar | prepend: '/images/' | relative_url }}" alt="{{ site.name | escape }}" width="480" height="670">
  <h1 id="profile-name">{{ site.name | escape }}</h1>
  <div class="intro">
    <p>I am a PhD candidate in statistics at the {{ site.author.employer }}, advised by <a href="https://bs.ustc.edu.cn/chinese/profile-578.html">Xinyu Zhang</a>.</p>
    <p>My research interests include model averaging, large language models and interval data.</p>
  </div>
  <div class="contact">
    <a href="mailto:{{ site.author.email }}">{% include icon.html name="email" %}Email</a>
    <a href="https://github.com/{{ site.author.github }}">{% include icon.html name="github" %}GitHub</a>
    <a href="{{ '/cv/' | relative_url }}">{% include icon.html name="file" %}Curriculum Vitae</a>
  </div>
</section>

<div class="home-columns">
  <section>
    <div class="group-head">
      <h2>Research</h2>
      <a class="more" href="{{ '/publications/' | relative_url }}">All research {% include icon.html name="arrow" %}</a>
    </div>
    {% for paper in site.publications reversed limit:2 %}
      {% include research-item.html paper=paper featured=true %}
    {% endfor %}
  </section>
  <section>
    <div class="group-head">
      <h2>Exploration</h2>
      <a class="more" href="{{ '/exploration/' | relative_url }}">View all {% include icon.html name="arrow" %}</a>
    </div>
    {% include resources.html compact=true %}
  </section>
</div>

{% if jekyll.environment == 'development' or site.data.visitors.enabled %}
  {% include visitors.html %}
{% endif %}
