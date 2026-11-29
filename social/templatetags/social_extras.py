from django import forms, template

register = template.Library()

_FA_DIGITS = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


@register.filter
def fa_num(value):
    """ارقام انگلیسی را فارسی می‌کند."""
    if value is None:
        return ''
    return str(value).translate(_FA_DIGITS)


@register.filter
def with_files(images):
    """فقط تصویرهایی که واقعاً فایل دارند (create_post ردیف Image خالی هم می‌سازد)."""
    return [img for img in images if img.image_file]


@register.filter
def is_liked_by(post, user):
    return user.is_authenticated and post.likes.filter(pk=user.pk).exists()


@register.filter
def is_saved_by(post, user):
    return user.is_authenticated and post.saved_by.filter(pk=user.pk).exists()


@register.filter
def is_followed_by(profile, viewer):
    return viewer.is_authenticated and profile.followers.filter(pk=viewer.pk).exists()


@register.filter
def bs_field(bound_field, extra_class=''):
    """کلاس‌های Bootstrap را موقع رندر به فیلد اضافه می‌کند (بدون دست زدن به forms.py)."""
    field = bound_field.field
    widget = field.widget

    if isinstance(widget, forms.CheckboxInput):
        base = 'form-check-input'
    elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
        base = 'form-select'
    else:
        base = 'form-control'

    classes = [c for c in widget.attrs.get('class', '').split() if c != 'input-sm']
    for c in (base, extra_class):
        if c and c not in classes:
            classes.append(c)
    if bound_field.errors:
        classes.append('is-invalid')

    attrs = {'class': ' '.join(classes)}
    if isinstance(widget, forms.Textarea):
        attrs['rows'] = 4

    use_widget = None
    if isinstance(widget, forms.ClearableFileInput):
        # ورودی ساده‌ی فایل، بدون "Currently / Clear" انگلیسی جنگو
        use_widget = forms.FileInput()
        if isinstance(field, forms.ImageField):
            attrs['accept'] = 'image/*'

    return bound_field.as_widget(widget=use_widget, attrs=attrs)
