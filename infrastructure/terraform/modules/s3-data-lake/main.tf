variable "bucket_name" { type = string }
variable "kms_key_arn" { type = string }
variable "environment" { type = string }

resource "aws_s3_bucket" "data_lake" {
  bucket = var.bucket_name
  tags = {
    Project     = "autonomy-cloud"
    Environment = var.environment
    DataClass   = "telemetry"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "sse" {
  bucket = aws_s3_bucket.data_lake.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = var.kms_key_arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "block" {
  bucket                  = aws_s3_bucket.data_lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
