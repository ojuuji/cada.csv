---
layout:
---

{%- assign files = "_js/*.js" | glob %}
{%- for file in files %}
// {{ file }}
(() => {

{% include_absolute {{ file }} %}
})();
{% endfor %}
