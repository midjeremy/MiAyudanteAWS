# Endurecimiento de la cuenta y de los datos (control de seguridad, a8 a a10 del checklist).

# Todo volumen EBS nuevo de la cuenta (en esta región) se crea cifrado con la llave de AWS
resource "aws_ebs_encryption_by_default" "cifrado" {
  enabled = true
}

# El bucket de mallas y respaldos nunca se publica: bloquea ACL y políticas públicas aunque alguien las agregue
resource "aws_s3_bucket_public_access_block" "mallas_privado" {
  bucket                  = data.aws_s3_bucket.mallas_bucket.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------------------------------------------------------
# Auditoría con CloudTrail (opcional: activar_cloudtrail = true). Registra quién hizo qué en la cuenta.
resource "aws_s3_bucket" "auditoria" {
  count         = var.activar_cloudtrail ? 1 : 0
  bucket        = "miayudante-auditoria-${data.aws_caller_identity.current.account_id}"
  force_destroy = false
}

resource "aws_s3_bucket_public_access_block" "auditoria" {
  count                   = var.activar_cloudtrail ? 1 : 0
  bucket                  = aws_s3_bucket.auditoria[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "auditoria" {
  count  = var.activar_cloudtrail ? 1 : 0
  bucket = aws_s3_bucket.auditoria[0].id
  rule {
    id     = "borrar-registros-antiguos"
    status = "Enabled"
    filter {}
    expiration {
      days = 365
    }
  }
}

data "aws_iam_policy_document" "auditoria" {
  count = var.activar_cloudtrail ? 1 : 0
  statement {
    sid       = "CloudTrailLeeAcl"
    actions   = ["s3:GetBucketAcl"]
    resources = [aws_s3_bucket.auditoria[0].arn]
    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }
  }
  statement {
    sid       = "CloudTrailEscribe"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.auditoria[0].arn}/AWSLogs/${data.aws_caller_identity.current.account_id}/*"]
    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "s3:x-amz-acl"
      values   = ["bucket-owner-full-control"]
    }
  }
}

resource "aws_s3_bucket_policy" "auditoria" {
  count  = var.activar_cloudtrail ? 1 : 0
  bucket = aws_s3_bucket.auditoria[0].id
  policy = data.aws_iam_policy_document.auditoria[0].json
}

resource "aws_cloudtrail" "auditoria" {
  count                         = var.activar_cloudtrail ? 1 : 0
  name                          = "miayudante-auditoria"
  s3_bucket_name                = aws_s3_bucket.auditoria[0].id
  include_global_service_events = true
  is_multi_region_trail         = true
  enable_log_file_validation    = true
  depends_on                    = [aws_s3_bucket_policy.auditoria]
}

# ---------------------------------------------------------------------------------------------------------------
# Presupuesto mensual (opcional: presupuesto_mensual_usd > 0). Avisa por correo antes de agotar los créditos.
resource "aws_budgets_budget" "mensual" {
  count        = var.presupuesto_mensual_usd > 0 && var.correo_alertas != "" ? 1 : 0
  name         = "miayudante-mensual"
  budget_type  = "COST"
  limit_amount = tostring(var.presupuesto_mensual_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.correo_alertas]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.correo_alertas]
  }
}
